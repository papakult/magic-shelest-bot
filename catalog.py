# -*- coding: utf-8 -*-
"""
Каталог услуг. Чтобы добавить платную услугу — добавьте запись сюда,
а в index.html повесьте кнопку onclick="payUsdt('ИД')".

price_rub — цена в рублях (счёт в CryptoBot выставляется в рублях,
клиент платит эквивалент в USDT — курс считает CryptoBot сам).
kind: "paid" — кнопка оплаты; "lead" — заявка Наталье без оплаты.
"""

CATALOG = {
    # id            заголовок                         цена ₽   тип
    "consult":    {"title": "Личная консультация",    "price_rub": 4000, "kind": "paid"},

    # Примеры для расширения (раскомментируйте и укажите цены, когда будут):
    # "channel_13": {"title": "Практика: 13 канал",    "price_rub": 3000, "kind": "paid"},
    # "theurgy_15": {"title": "Теургия: 15 канал",     "price_rub": 5000, "kind": "paid"},
}


def get(product_id: str):
    return CATALOG.get(product_id)
