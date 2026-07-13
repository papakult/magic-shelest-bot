# -*- coding: utf-8 -*-
"""Уведомления клиенту и Наталье (админам) при оплате и заявках."""
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

import config
import db
from crypto_pay import parse_payload

logger = logging.getLogger("notifications")


async def _safe_send(bot: Bot, chat_id: int, text: str):
    try:
        await bot.send_message(chat_id, text)
        return True
    except TelegramAPIError as e:
        logger.warning("Не удалось отправить сообщение %s: %s", chat_id, e)
        return False


async def notify_admins(bot: Bot, text: str):
    for admin_id in config.ADMIN_IDS:
        await _safe_send(bot, admin_id, text)


async def handle_paid_invoice(bot: Bot, invoice: dict):
    """
    Вызывается из вебхука и из поллера. Идемпотентна: реально уведомляет
    только один раз на счёт (через try_mark_notified).
    """
    invoice_id = invoice.get("invoice_id")
    data = parse_payload(invoice.get("payload", ""))
    user_id = data.get("uid")
    username = data.get("un") or ""
    title = data.get("title") or "услуга"
    amount_rub = data.get("rub")

    if invoice_id is None:
        return

    first = await db.try_mark_notified(invoice_id)
    if not first:
        return  # уже уведомляли — выходим

    # Сумма и актив, которыми реально оплатили (для админа).
    paid_asset = invoice.get("asset") or invoice.get("paid_asset") or "USDT"
    paid_amount = invoice.get("paid_amount") or invoice.get("amount")

    price_line = f"{amount_rub} ₽" if amount_rub else ""

    # 1) Клиенту — подтверждение.
    if user_id:
        await _safe_send(
            bot,
            int(user_id),
            "✅ Оплата получена!\n\n"
            f"Услуга: <b>{title}</b>\n"
            "Наталья скоро свяжется с вами, чтобы согласовать детали. Спасибо! ✨",
        )

    # 2) Наталье/админам — заявка.
    uname = f"@{username}" if username else f"id{user_id}"
    await notify_admins(
        bot,
        "💰 <b>Новая ОПЛАТА</b>\n\n"
        f"Услуга: <b>{title}</b>\n"
        f"Сумма: {price_line} (оплачено ~{paid_amount} {paid_asset})\n"
        f"Клиент: {uname}\n"
        f"Счёт №{invoice_id}",
    )
    logger.info("Оплата обработана: счёт %s, услуга %s, клиент %s", invoice_id, title, uname)


async def handle_lead(bot: Bot, user_id: int, username: str, title: str):
    """Бесплатная заявка «Записаться» — уведомить клиента и Наталью без оплаты."""
    await _safe_send(
        bot,
        user_id,
        f"📝 Заявка принята: <b>{title}</b>\n\n"
        "Наталья скоро напишет вам, чтобы согласовать детали. ✨",
    )
    uname = f"@{username}" if username else f"id{user_id}"
    await notify_admins(
        bot,
        "🖐 <b>Новая ЗАЯВКА</b> (без оплаты)\n\n"
        f"Услуга: <b>{title}</b>\n"
        f"Клиент: {uname}",
    )
