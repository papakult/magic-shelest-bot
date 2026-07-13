# -*- coding: utf-8 -*-
"""Конфигурация из переменных окружения."""
import os


def _clean(v: str) -> str:
    return (v or "").strip()


BOT_TOKEN = _clean(os.getenv("BOT_TOKEN"))
WEBAPP_URL = _clean(os.getenv("WEBAPP_URL"))            # https://...vercel.app (Mini App)
CRYPTO_PAY_TOKEN = _clean(os.getenv("CRYPTO_PAY_TOKEN"))  # токен приложения из @CryptoBot
CRYPTO_PAY_TESTNET = _clean(os.getenv("CRYPTO_PAY_TESTNET")).lower() in ("1", "true", "yes")

# Публичный HTTPS-адрес этого бота (Railway выдаёт домен вида https://xxx.up.railway.app).
# Нужен для кнопки «вернуться в бот» после оплаты и для вебхука CryptoBot.
PUBLIC_URL = _clean(os.getenv("PUBLIC_URL")).rstrip("/")

# Порт веб-сервера. Railway передаёт PORT сам.
PORT = int(_clean(os.getenv("PORT")) or "8080")

ADMIN_IDS = {
    int(x) for x in _clean(os.getenv("ADMIN_IDS")).replace(" ", "").split(",") if x.isdigit()
}

# Срок жизни счёта, сек (по умолчанию 1 час).
INVOICE_EXPIRES_IN = int(_clean(os.getenv("INVOICE_EXPIRES_IN")) or "3600")

CRYPTO_PAY_API_BASE = (
    "https://testnet-pay.crypt.bot/api" if CRYPTO_PAY_TESTNET else "https://pay.crypt.bot/api"
)


def validate() -> None:
    missing = []
    if not BOT_TOKEN:
        missing.append("BOT_TOKEN")
    if not WEBAPP_URL:
        missing.append("WEBAPP_URL")
    if not CRYPTO_PAY_TOKEN:
        missing.append("CRYPTO_PAY_TOKEN")
    if missing:
        raise RuntimeError(
            "Не заданы переменные окружения: " + ", ".join(missing) +
            ". Заполните их в .env (локально) или в Variables на Railway."
        )
    if not WEBAPP_URL.startswith("https://"):
        raise RuntimeError("WEBAPP_URL должен начинаться с https:// (Telegram открывает Web App только по HTTPS).")
