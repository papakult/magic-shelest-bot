# -*- coding: utf-8 -*-
"""
Magic Shelest — Telegram-бот + Mini App + автооплата USDT (CryptoBot).

Один процесс запускает одновременно:
  • aiogram polling (команды бота)
  • aiohttp сервер (создание счёта из Mini App + вебхук CryptoBot)
  • фоновый поллер оплат (резерв на случай, если вебхук не настроен/не дошёл)

Режим polling для Telegram — чтобы не засыпал без вебхука (по алгоритму проекта).
"""
import asyncio
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo,
    MenuButtonWebApp,
    BotCommand,
)
from aiohttp import web

import config
import db
import notifications
from app_server import build_app
from crypto_pay import CryptoPay

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("magic-shelest-bot")

config.validate()

bot = Bot(token=config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()
crypto = CryptoPay(config.CRYPTO_PAY_TOKEN, config.CRYPTO_PAY_API_BASE)

WELCOME = (
    "✨ <b>Magic Shelest</b>\n\n"
    "Эзотерика и астрология Натальи Шелест: методы работы, персональные теургии, "
    "личная консультация и Карта дня.\n\n"
    "Нажмите кнопку ниже, чтобы открыть приложение 👇"
)
OPEN_BTN = "🔮 Открыть Magic Shelest"


def app_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=OPEN_BTN, web_app=WebAppInfo(url=config.WEBAPP_URL))]]
    )


@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(WELCOME, reply_markup=app_kb())


@dp.message(Command("app"))
async def cmd_app(message: Message):
    await message.answer("Открыть приложение:", reply_markup=app_kb())


@dp.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "Команды:\n/start — открыть приложение\n/app — приложение\n/help — помощь\n\n"
        "Приложение также открывается синей кнопкой «Меню» слева от поля ввода.",
        reply_markup=app_kb(),
    )


@dp.message(F.web_app_data)
async def on_web_app_data(message: Message):
    # Резервный канал, если Mini App отправит данные напрямую в бот.
    logger.info("web_app_data от %s: %s", message.from_user.id, message.web_app_data.data)
    await message.answer("Спасибо! Заявка получена ✨")


# ------------------------------------------------------------- фоновый поллер оплат
async def payments_poller():
    """Каждые 20 сек проверяет активные счета и обрабатывает оплаченные."""
    while True:
        try:
            ids = await db.get_active_invoice_ids()
            if ids:
                invoices = await crypto.get_invoices_by_ids(ids)
                for inv in invoices:
                    if inv.get("status") == "paid":
                        await notifications.handle_paid_invoice(bot, inv)
        except Exception as e:
            logger.warning("Поллер оплат: %s", e)
        await asyncio.sleep(20)


# ------------------------------------------------------------- запуск
async def on_startup(bot_username: str):
    await bot.set_chat_menu_button(
        menu_button=MenuButtonWebApp(text="Приложение", web_app=WebAppInfo(url=config.WEBAPP_URL))
    )
    await bot.set_my_commands([
        BotCommand(command="start", description="Открыть Magic Shelest"),
        BotCommand(command="app", description="Открыть приложение"),
        BotCommand(command="help", description="Помощь"),
    ])
    logger.info("Бот @%s запущен. Mini App: %s", bot_username, config.WEBAPP_URL)
    if not config.PUBLIC_URL:
        logger.warning("PUBLIC_URL не задан — вебхук CryptoBot работать не будет, "
                       "оплаты подтвердит фоновый поллер (с задержкой до 20 сек).")


async def main():
    await db.init()

    # Проверяем CryptoBot и узнаём username бота (для кнопки возврата после оплаты).
    me = await bot.get_me()
    try:
        app_info = await crypto.get_me()
        logger.info("CryptoBot подключён: app_id=%s", app_info.get("app_id"))
    except Exception as e:
        logger.error("Не удалось подключиться к CryptoBot: %s", e)

    await on_startup(me.username)

    # Веб-сервер (Mini App + вебхук CryptoBot)
    app = build_app(bot, crypto, me.username)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", config.PORT)
    await site.start()
    logger.info("Веб-сервер слушает 0.0.0.0:%s", config.PORT)

    # Фоновый поллер оплат
    poller = asyncio.create_task(payments_poller())

    try:
        await dp.start_polling(bot, drop_pending_updates=True)
    finally:
        poller.cancel()
        await crypto.close()
        await runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Бот остановлен.")
