# -*- coding: utf-8 -*-
"""
Клиент Crypto Pay API (@CryptoBot).
Документация: https://help.send.tg/en/articles/10279948-crypto-pay-api
"""
import hashlib
import hmac
import json
import logging

import aiohttp

import config

logger = logging.getLogger("crypto_pay")


class CryptoPayError(Exception):
    pass


class CryptoPay:
    def __init__(self, token: str, api_base: str):
        self.token = token
        self.api_base = api_base.rstrip("/")
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={"Crypto-Pay-API-Token": self.token}
            )
        return self._session

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    async def _call(self, method: str, params: dict | None = None) -> dict:
        session = await self._get_session()
        url = f"{self.api_base}/{method}"
        async with session.post(url, json=params or {}) as resp:
            data = await resp.json()
        if not data.get("ok"):
            raise CryptoPayError(f"{method} -> {data.get('error')}")
        return data["result"]

    async def get_me(self) -> dict:
        return await self._call("getMe")

    async def create_invoice(
        self,
        amount,
        *,
        fiat: str = "RUB",
        accepted_assets: str = "USDT",
        description: str = "",
        payload: str = "",
        paid_btn_name: str | None = None,
        paid_btn_url: str | None = None,
        expires_in: int = 3600,
    ) -> dict:
        params = {
            "currency_type": "fiat",
            "fiat": fiat,
            "accepted_assets": accepted_assets,
            "amount": str(amount),
            "description": description[:1024],
            "payload": payload[:4096],
            "expires_in": expires_in,
        }
        if paid_btn_name and paid_btn_url:
            params["paid_btn_name"] = paid_btn_name
            params["paid_btn_url"] = paid_btn_url
        return await self._call("createInvoice", params)

    async def get_invoices_by_ids(self, invoice_ids: list[int]) -> list[dict]:
        if not invoice_ids:
            return []
        ids = ",".join(str(i) for i in invoice_ids)
        result = await self._call("getInvoices", {"invoice_ids": ids})
        # API может вернуть {"items":[...]} или список — обрабатываем оба варианта.
        if isinstance(result, dict):
            return result.get("items", [])
        return result or []

    def verify_webhook(self, raw_body: str, signature: str) -> bool:
        """
        Проверка подписи вебхука.
        secret = SHA256(token); HMAC-SHA256(secret, raw_body) == crypto-pay-api-signature
        """
        if not signature:
            return False
        secret = hashlib.sha256(self.token.encode()).digest()
        check = hmac.new(secret, raw_body.encode(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(check, signature)


def parse_payload(payload: str) -> dict:
    try:
        return json.loads(payload) if payload else {}
    except (ValueError, TypeError):
        return {}
