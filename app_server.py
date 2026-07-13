# -*- coding: utf-8 -*-
"""
Веб-сервер (aiohttp) для Mini App и вебхука CryptoBot.

Маршруты:
  GET  /                      — health-check
  POST /api/create-invoice    — Mini App просит счёт на оплату (USDT через CryptoBot)
  POST /api/lead              — Mini App отправляет бесплатную заявку «Записаться»
  POST /api/crypto-webhook    — CryptoBot присылает уведомление об оплате
"""
import json
import logging
from datetime import datetime, timezone
from urllib.parse import urlparse

from aiogram.utils.web_app import safe_parse_webapp_init_data
from aiohttp import web

import config
import catalog
import db
import notifications

logger = logging.getLogger("server")


# ----------------------------------------------------------------- CORS
def _webapp_origin() -> str:
    """
    Origin браузера — это только scheme://host (без пути).
    Напр. WEBAPP_URL = https://papakult.github.io/magic-shelest-miniapp/
    -> origin = https://papakult.github.io
    """
    p = urlparse(config.WEBAPP_URL or "")
    if p.scheme and p.netloc:
        return f"{p.scheme}://{p.netloc}"
    return "*"


def _cors_headers() -> dict:
    return {
        "Access-Control-Allow-Origin": _webapp_origin(),
        "Access-Control-Allow-Methods": "POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
        "Access-Control-Max-Age": "86400",
    }


def _json(data: dict, status: int = 200) -> web.Response:
    return web.json_response(data, status=status, headers=_cors_headers())


async def handle_options(request: web.Request) -> web.Response:
    return web.Response(status=204, headers=_cors_headers())


# ----------------------------------------------------------------- helpers
def _auth_user(request: web.Request, body: dict):
    """Проверяет initData Telegram и возвращает (user_id, username) или None."""
    init_data = body.get("init_data") or ""
    if not init_data:
        return None
    try:
        parsed = safe_parse_webapp_init_data(config.BOT_TOKEN, init_data)
    except Exception as e:  # подпись невалидна / устарела
        logger.warning("initData не прошла проверку: %s", e)
        return None
    user = parsed.user
    if not user:
        return None
    return user.id, (user.username or "")


# ----------------------------------------------------------------- routes
async def health(request: web.Request) -> web.Response:
    return web.Response(text="Magic Shelest bot is running ✨")


async def create_invoice(request: web.Request) -> web.Response:
    try:
        body = await request.json()
    except Exception:
        return _json({"ok": False, "error": "bad_json"}, 400)

    auth = _auth_user(request, body)
    if not auth:
        return _json({"ok": False, "error": "unauthorized"}, 401)
    user_id, username = auth

    product_id = body.get("product_id")
    product = catalog.get(product_id)
    if not product or product.get("kind") != "paid":
        return _json({"ok": False, "error": "unknown_product"}, 400)

    title = product["title"]
    amount_rub = product["price_rub"]
    crypto = request.app["crypto"]
    bot_username = request.app.get("bot_username") or ""

    payload = json.dumps(
        {"uid": user_id, "un": username, "pid": product_id, "title": title, "rub": amount_rub},
        ensure_ascii=False,
    )
    paid_btn_url = f"https://t.me/{bot_username}" if bot_username else None

    try:
        invoice = await crypto.create_invoice(
            amount=amount_rub,
            fiat="RUB",
            accepted_assets="USDT",
            description=f"{title} — Magic Shelest",
            payload=payload,
            paid_btn_name="openBot" if paid_btn_url else None,
            paid_btn_url=paid_btn_url,
            expires_in=config.INVOICE_EXPIRES_IN,
        )
    except Exception as e:
        logger.exception("Ошибка создания счёта: %s", e)
        return _json({"ok": False, "error": "invoice_failed"}, 502)

    created_at = datetime.now(timezone.utc).isoformat()
    try:
        await db.add_order(
            invoice["invoice_id"], user_id, username, product_id, title, amount_rub, created_at
        )
    except Exception as e:
        logger.warning("Не удалось записать заказ в БД: %s", e)

    pay_url = (
        invoice.get("mini_app_invoice_url")
        or invoice.get("bot_invoice_url")
        or invoice.get("web_app_invoice_url")
    )
    return _json({"ok": True, "pay_url": pay_url, "invoice_id": invoice["invoice_id"]})


async def lead(request: web.Request) -> web.Response:
    try:
        body = await request.json()
    except Exception:
        return _json({"ok": False, "error": "bad_json"}, 400)

    auth = _auth_user(request, body)
    if not auth:
        return _json({"ok": False, "error": "unauthorized"}, 401)
    user_id, username = auth

    # Заголовок из каталога (если id известен) либо переданный текст.
    product = catalog.get(body.get("product_id"))
    title = product["title"] if product else (body.get("title") or "заявка")

    await notifications.handle_lead(request.app["bot"], user_id, username, title)
    return _json({"ok": True})


async def crypto_webhook(request: web.Request) -> web.Response:
    raw = await request.text()
    signature = request.headers.get("crypto-pay-api-signature", "")
    crypto = request.app["crypto"]
    if not crypto.verify_webhook(raw, signature):
        logger.warning("Вебхук с неверной подписью отклонён.")
        return web.Response(status=403, text="bad signature")

    try:
        update = json.loads(raw)
    except Exception:
        return web.Response(status=400, text="bad json")

    if update.get("update_type") == "invoice_paid":
        invoice = update.get("payload", {})
        await notifications.handle_paid_invoice(request.app["bot"], invoice)

    return web.Response(text="ok")


def build_app(bot, crypto, bot_username: str) -> web.Application:
    app = web.Application()
    app["bot"] = bot
    app["crypto"] = crypto
    app["bot_username"] = bot_username

    app.router.add_get("/", health)
    app.router.add_post("/api/create-invoice", create_invoice)
    app.router.add_post("/api/lead", lead)
    app.router.add_post("/api/crypto-webhook", crypto_webhook)
    # CORS preflight
    app.router.add_options("/api/create-invoice", handle_options)
    app.router.add_options("/api/lead", handle_options)
    return app
