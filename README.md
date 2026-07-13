# Magic Shelest — Telegram-бот + Mini App + автооплата USDT

Мини-приложение «Magic Shelest» (эзотерика Натальи Шелест) с автоматической
оплатой в USDT через **CryptoBot** и ручным СБП для рублей.

- **Mini App** (`deploy/`) — статика на **Vercel** (`index.html` + фото + `vercel.json`).
- **Бот** (`bot/`) — **aiogram** (polling) + мини-сервер **aiohttp**, хостинг на **Railway**.
- **Оплата USDT** — CryptoBot (Crypto Pay API): счёт в рублях, оплата в USDT, авто-подтверждение.
- После оплаты бот пишет клиенту «оплата получена» и шлёт Наталье заявку (кто, что, сколько).

---

## Как это работает

1. Клиент открывает Mini App в боте, жмёт «Оплатить в USDT» у услуги.
2. Mini App шлёт запрос на сервер бота (`/api/create-invoice`), тот создаёт счёт в CryptoBot и возвращает ссылку на оплату.
3. Клиент оплачивает в CryptoBot (внутри Telegram).
4. CryptoBot сообщает боту об оплате — через **вебхук** (мгновенно) и/или **фоновый поллер** (резерв, до 20 сек).
5. Бот подтверждает клиенту и уведомляет Наталью.

Рубли (СБП) — вручную: клиент видит номер, копирует в один тап, переводит, присылает скрин.

---

## Шаг 1. Создать бота

[@BotFather](https://t.me/BotFather) → `/newbot` → имя → username на `_bot` → скопировать **токен**.

## Шаг 2. Создать приложение в CryptoBot

[@CryptoBot](https://t.me/CryptoBot) (или @send) → **Crypto Pay** → **Create App** →
получить **API Token**. Это `CRYPTO_PAY_TOKEN`. Там же можно пополнять/выводить средства.

## Шаг 3. Задеплоить Mini App на Vercel

Папка `deploy/` (`index.html`, `natalia-hero-v3.jpg`, `vercel.json`) → репозиторий на GitHub →
[vercel.com](https://vercel.com) → **Add New → Project → Import** → **Deploy**.
Скопировать URL вида `https://magic-shelest.vercel.app` — это `WEBAPP_URL`.

## Шаг 4. Задеплоить бота на Railway

Папка `bot/` → отдельный репозиторий на GitHub (без `.env`!) →
[railway.com](https://railway.com) → **New Project → Deploy from GitHub repo**.

**Variables** (Settings → Variables):

| Переменная | Значение |
|---|---|
| `BOT_TOKEN` | токен от BotFather |
| `WEBAPP_URL` | URL Mini App с Vercel (`https://...vercel.app`) |
| `CRYPTO_PAY_TOKEN` | токен приложения из CryptoBot |
| `PUBLIC_URL` | публичный домен бота (см. ниже) |
| `ADMIN_IDS` | Telegram ID Натальи (узнать: [@userinfobot](https://t.me/userinfobot)) |

**Публичный домен:** Railway → Settings → Networking → **Generate Domain** →
получите `https://xxx.up.railway.app`. Впишите его в `PUBLIC_URL`.

## Шаг 5. Настроить вебхук CryptoBot (рекомендуется)

@CryptoBot → Crypto Pay → ваше приложение → **Webhooks** → включить и вписать:
```
https://xxx.up.railway.app/api/crypto-webhook
```
Даже без этого шага оплаты подтвердит фоновый поллер — но с вебхуком это мгновенно.

## Шаг 6. Вписать адрес бота в Mini App

В `deploy/index.html` замените плейсхолдеры (find & replace) и передеплойте Vercel:

| Маркер | Значение |
|---|---|
| `TODO_BOT_SERVER_URL` | публичный домен бота с Railway (`https://xxx.up.railway.app`) |
| `TODO_username_natalii` | личный username Натальи (без `@`) |
| `TODO_channel_username` | username Telegram-канала (без `@`), 10 мест |
| `TODO_НОМЕР_ТЕЛЕФОНА` | номер для СБП (2 места) |

> Оплата USDT заработает только после того, как `TODO_BOT_SERVER_URL` заменён на реальный домен Railway.

---

## Локальный тест (по желанию)

```bash
cp .env.example .env      # заполнить BOT_TOKEN, WEBAPP_URL, CRYPTO_PAY_TOKEN
pip install -r requirements.txt
python bot.py
```
⚠️ Нельзя запускать бота локально и на Railway одновременно — будет `TelegramConflictError`.

## Чек-лист проверки после деплоя

- [ ] `/start` в боте → появляется кнопка «Открыть Magic Shelest», приложение открывается.
- [ ] Синяя кнопка «Меню» слева от поля ввода тоже открывает приложение.
- [ ] Кнопка «Оплатить в USDT · 4000 ₽» → открывается счёт CryptoBot на ~эквивалент 4000 ₽.
- [ ] После тестовой оплаты (можно `CRYPTO_PAY_TESTNET=true` + @CryptoTestnetBot) клиенту приходит «Оплата получена», Наталье — заявка.
- [ ] «Оплатить в рублях (СБП)» прокручивает к номеру, «Скопировать номер» копирует.

---

## Добавить другие платные услуги

1. В `bot/catalog.py` добавьте запись с ценой:
   ```python
   "theurgy_15": {"title": "Теургия: 15 канал", "price_rub": 5000, "kind": "paid"},
   ```
2. В `deploy/index.html` у нужной услуги повесьте кнопку:
   ```html
   <button class="btn-primary" onclick="payUsdt('theurgy_15')">Оплатить в USDT</button>
   ```
3. Передеплой Railway (авто по git push) и Vercel.

---

## Структура

```
deploy/                     # → Vercel (Mini App)
├── index.html
├── natalia-hero-v3.jpg
└── vercel.json

bot/                        # → Railway (бот + сервер оплат)
├── bot.py                  # запуск: polling + веб-сервер + поллер оплат
├── config.py               # переменные окружения
├── catalog.py              # каталог услуг и цены
├── crypto_pay.py           # клиент Crypto Pay API + подпись вебхука
├── app_server.py           # aiohttp: /api/create-invoice, /api/lead, /api/crypto-webhook
├── db.py                   # SQLite-хранилище заказов (идемпотентность)
├── notifications.py        # уведомления клиенту и Наталье
├── requirements.txt
├── Dockerfile
├── Procfile
├── .env.example
└── .gitignore
```
