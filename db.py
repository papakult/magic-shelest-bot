# -*- coding: utf-8 -*-
"""
Лёгкое хранилище заказов на SQLite (aiosqlite).

Важно: критичные для уведомления данные (кто, что купил) дублируются в payload
самого счёта CryptoBot, поэтому даже если файл БД сбросится при передеплое на
Railway — бот всё равно уведомит нужного человека из payload. БД нужна прежде
всего для идемпотентности (не уведомить дважды) и истории.

Для продакшена с сохранением истории между передеплоями подключите том Railway
или Postgres — см. README.
"""
import aiosqlite

DB_PATH = "orders.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    invoice_id   INTEGER PRIMARY KEY,
    user_id      INTEGER NOT NULL,
    username     TEXT,
    product_id   TEXT NOT NULL,
    title        TEXT NOT NULL,
    amount_rub   REAL NOT NULL,
    status       TEXT NOT NULL DEFAULT 'active',   -- active | paid | notified
    created_at   TEXT NOT NULL
);
"""


async def init():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(_SCHEMA)
        await db.commit()


async def add_order(invoice_id, user_id, username, product_id, title, amount_rub, created_at):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO orders "
            "(invoice_id,user_id,username,product_id,title,amount_rub,status,created_at) "
            "VALUES (?,?,?,?,?,?,'active',?)",
            (invoice_id, user_id, username, product_id, title, amount_rub, created_at),
        )
        await db.commit()


async def try_mark_notified(invoice_id) -> bool:
    """
    Атомарно помечает заказ как 'notified'. Возвращает True, только если
    ЭТОТ вызов первым сменил статус (значит именно он должен слать уведомление).
    Защищает от двойного уведомления (вебхук + поллинг).
    """
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "UPDATE orders SET status='notified' WHERE invoice_id=? AND status!='notified'",
            (invoice_id,),
        )
        await db.commit()
        return cur.rowcount > 0


async def get_active_invoice_ids():
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT invoice_id FROM orders WHERE status='active'")
        rows = await cur.fetchall()
        return [r[0] for r in rows]
