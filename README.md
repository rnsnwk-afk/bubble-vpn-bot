<div align="center">

# Bubble VPN

**VPN-сервис в Telegram: подписки за Stars, Mini App с плавными анимациями, выдача ключей VLESS.**

[![tests](https://github.com/rnsnwk-afk/bubble-vpn-bot/actions/workflows/tests.yml/badge.svg)](https://github.com/rnsnwk-afk/bubble-vpn-bot/actions/workflows/tests.yml) ![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white) ![aiogram](https://img.shields.io/badge/aiogram-3.x-2CA5E0?logo=telegram&logoColor=white) ![Telegram Stars](https://img.shields.io/badge/оплата-Telegram%20Stars-F5B700) ![Mini App](https://img.shields.io/badge/Telegram-Mini%20App-26A5E4) ![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white) ![License: MIT](https://img.shields.io/badge/license-MIT-green)

</div>

<p align="center"><a href="https://t.me/BubbleVpnAppBot"><img src="https://img.shields.io/badge/Живое_демо-@BubbleVpnAppBot-26A5E4?style=for-the-badge&logo=telegram&logoColor=white" alt="демо"></a></p>

<p align="center"><b>Попробовать:</b> <a href="https://t.me/BubbleVpnAppBot">@BubbleVpnAppBot</a>. Нажми «Старт», затем кнопку меню: откроется Mini App. Оплата в демо-режиме, звёзды не списываются, ключ VPN тестовый.</p>

<p align="center"><img src="docs/banner.png" width="720" alt="banner"></p>

## Скриншоты

<p align="center"><img src="docs/screens.png" width="100%" alt="Mini App"></p>

## Описание

Продажа VPN-подписок прямо в Telegram. Пользователь открывает приложение кнопкой в боте, берёт пробный период или платит (Stars, СБП, крипта) и подключает устройство в один тап. Ключи создаются в панели **3x-ui** (VLESS Reality).

![Архитектура](docs/architecture.svg)

## Mini App

Дизайн собран по системе «Slush» (design.md): пастельная «бумага», контуры 1px, кнопки-пилюли, шесть цветов-стикеров, сжатый заголовочный шрифт. Градиентов и теней нет: глубину дают цветовые полосы и обводки.

| Экран | Что там |
|---|---|
| Главная | Огромный счётчик оставшихся дней на синей ленте, трафик, устройства. Без подписки показывается «VPN OFF» и карточка пробного периода |
| Тарифы | Карточки-стикеры: месяц, 3 месяца, год; скидки на бейджах. Оплата в шторке: Stars, СБП или CryptoBot |
| Подключить | Выбор платформы (iPhone, Android, Windows, macOS), 3 шага, кнопка «Добавить в Happ / v2RayTun / Hiddify» по deep link, копирование ссылки-подписки |
| Профиль | История оплат, FAQ, поддержка |

Анимации анимируют только `transform` и `opacity`, поэтому идут плавно и на слабых телефонах:
- экраны въезжают в сторону выбранной вкладки, элементы появляются по очереди, лесенкой;
- лента въезжает и колышется, стикеры выпрыгивают и плавают, дни отсчитываются числом при открытии и после оплаты, полоса трафика заполняется;
- чёрная «пилюля» перетекает между вкладками;
- шторку можно смахнуть вниз, после оплаты вылетает конфетти, FAQ раскрывается плавно;
- при `prefers-reduced-motion` всё движение отключается.

Проверено по чек-листу UI UX Pro Max:
- кнопки от 44 px, кнопки и иконки на SVG без эмодзи;
- контраст текста от 4.5:1;
- safe-area и `prefers-reduced-motion` учтены, `overscroll-behavior` настроен;
- шторка закрывается кнопкой «Назад» Telegram, тактильный отклик при нажатиях.

Скриншоты всех экранов рендерятся командой `python -m tests.preview preview/` (headless Chromium, Telegram для этого не нужен).

## Безопасность

- **Telegram initData.** Каждый запрос API подписан Telegram: бот проверяет HMAC-SHA256 и свежесть. `user_id` берётся только из подписанных данных, поэтому чужие заказы и чужую подписку не увидеть и не оплатить (покрыто тестами).
- **Оплата применяется ровно один раз.** Отметка «оплачено» и продление подписки идут одной транзакцией (`applied=1`). Повторные уведомления ничего не меняют.
- **Продление без потерь.** Новый срок считается как `max(сейчас, текущий срок) + N дней`: неиспользованные дни и пробный период сохраняются.
- **Stars.** Счёт создаётся через `createInvoiceLink`, на pre-checkout проверяются владелец, токен заказа, валюта `XTR` и сумма.
- **СБП и CryptoBot.** Оплата засчитывается только по ответу API платёжки: сверяются сумма и номер заказа.
- **Источник правды — база бота.** В 3x-ui отправляется абсолютный срок и лимиты, поэтому повторная синхронизация безопасна. Если панель недоступна, синхронизация повторяется автоматически.
- **Пробный период** выдаётся один раз на пользователя и только тем, у кого ещё не было подписки.
- **API.** Заголовки `nosniff` и `no-store`, ограничение размера тела запроса, лимит заказов в час.

## Запуск

```bash
pip install -r requirements.txt
cp .env.example .env        # BOT_TOKEN, ADMIN_IDS
./run.sh                    # поднимет туннель Cloudflare и бота; кнопка «VPN» появится в меню бота
```

`run.sh` работает как сторож. Временный туннель Cloudflare не переживает обрывов сети, поэтому скрипт раз в минуту проверяет публичный адрес. Если адрес умер, скрипт поднимает новый туннель и перезапускает бота, а кнопка меню обновляется сама. Если в `.env` задан `WEBAPP_URL` (свой домен), сторож не нужен, и бот просто запускается.

Для продакшена задай свой домен в `WEBAPP_URL`: nginx или caddy с HTTPS проксирует на `WEBAPP_PORT`.

### Подключение 3x-ui (v3)

1. В панели: **Настройки → API Tokens** → создать токен и вписать его в `XUI_TOKEN`.
2. Создать инбаунд VLESS Reality и указать его ID в `XUI_INBOUND_IDS`.
3. Включить подписку (**Настройки → Подписка**) и указать её URI в `XUI_SUB_BASE`.
4. Поставить `VPN_MODE=xui`.

Бот использует `POST /panel/api/clients/add`, `POST /panel/api/clients/update/{email}`, `GET /panel/api/clients/traffic/{email}` и `GET /panel/api/clients/subLinks/{subId}`. Клиент называется `tg<telegram id>` и получает `tgId`, лимит устройств (`limitIp`), трафик и срок.

## Тесты

```bash
python -m unittest -v tests.test_vpn   # 16 тестов: initData, продление, Stars, 3x-ui (фейковый сервер), изоляция API
python -m tests.preview preview/       # скриншоты Mini App
```

## Структура

```
bot/
  main.py              бот + веб-сервер Mini App в одном процессе
  webapp.py            API Mini App, проверка initData, статика
  services/subs.py     тарифы, заказы, оплаты, продление, синк, напоминания
  services/vpn.py      адаптеры: 3x-ui v3 (Bearer API) / демо
  services/platega.py, services/cryptobot.py
  db.py                SQLite: пользователи-подписки, заказы
webapp/                index.html, static/app.css, static/app.js
docs/architecture.svg
run.sh                 туннель Cloudflare + запуск
```

---

<p align="center">Автор: <b>severom</b> · нужен похожий бот? Пишите в Telegram <a href="https://t.me/cunemu"><b>@cunemu</b></a></p>
