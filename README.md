<p align="center">
  <a id="top"></a>
  <picture>
    <source media="(max-width: 576px) and (prefers-color-scheme: light)" srcset="docs/readme/compact-light.svg">
    <source media="(max-width: 576px)" srcset="docs/readme/compact.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/readme/cover-light.svg">
    <img src="docs/readme/cover.svg" alt="Bubble VPN — VPN по подписке в Telegram" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://t.me/BubbleVpnAppBot"><img src="docs/readme/demo-mint.svg" alt="Демо" width="105"></a> &nbsp;
  <a href="#start"><img src="docs/readme/start.svg" alt="Запуск" width="112"></a> &nbsp;
  <a href="https://rnsnwk-afk.github.io/bubble-vpn-bot/"><img src="docs/showcase/site.svg" alt="Обзор" width="115"></a>
</p>

<p align="center"><strong>VPN-сервис в Telegram: подписки за Stars, Mini App с плавными анимациями, выдача ключей VLESS.</strong></p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/actions/workflows/tests.yml"><img src="https://github.com/rnsnwk-afk/bubble-vpn-bot/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/aiogram-3.x-2CA5E0?logo=telegram&logoColor=white" alt="aiogram 3">
  <img src="https://img.shields.io/badge/Telegram_Stars-F5B700?logo=telegram&logoColor=white" alt="Telegram Stars">
  <img src="https://img.shields.io/badge/Telegram-Mini_App-26A5E4?logo=telegram&logoColor=white" alt="Mini App">
  <img src="https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white" alt="SQLite">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-View_and_Reference-lightgrey" alt="View and Reference License"></a>
</p>

<p align="center">
  <a href="#stats">Статистика</a> · <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/discussions">Обсуждения</a> · <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/releases">Релизы</a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/bubble-vpn-bot/#flow"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/demo-light.svg"><img src="docs/showcase/demo.svg" alt="Подписка → Telegram Stars → Ключ VLESS" width="100%"></picture></a>
</p>

<p align="center"><b>Попробовать:</b> <a href="https://t.me/BubbleVpnAppBot">@BubbleVpnAppBot</a>. Нажми «Старт», затем кнопку меню: откроется Mini App. Оплата в демо-режиме, звёзды не списываются, ключ VPN тестовый.</p>

## <a><img src="docs/readme/shield.svg" width="35" alt="" align="absmiddle"></a>Скриншоты

<p align="center"><img src="docs/screens.png" width="100%" alt="Mini App"></p>

## <a><img src="docs/readme/shield.svg" width="35" alt="" align="absmiddle"></a>Описание

Продажа VPN-подписок прямо в Telegram. Пользователь открывает приложение кнопкой в боте, берёт пробный период или платит (Stars, СБП, крипта) и подключает устройство в один тап. Ключи создаются в панели **3x-ui** (VLESS Reality).

![Архитектура](docs/architecture.svg)

## <a><img src="docs/readme/phone.svg" width="35" alt="" align="absmiddle"></a>Mini App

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

## <a><img src="docs/readme/shield.svg" width="35" alt="" align="absmiddle"></a>Безопасность

- **Telegram initData.** Каждый запрос API подписан Telegram: бот проверяет HMAC-SHA256 и свежесть. `user_id` берётся только из подписанных данных, поэтому чужие заказы и чужую подписку не увидеть и не оплатить (покрыто тестами).
- **Оплата применяется ровно один раз.** Отметка «оплачено» и продление подписки идут одной транзакцией (`applied=1`). Повторные уведомления ничего не меняют.
- **Продление без потерь.** Новый срок считается как `max(сейчас, текущий срок) + N дней`: неиспользованные дни и пробный период сохраняются.
- **Stars.** Счёт создаётся через `createInvoiceLink`, на pre-checkout проверяются владелец, токен заказа, валюта `XTR` и сумма.
- **СБП и CryptoBot.** Оплата засчитывается только по ответу API платёжки: сверяются сумма и номер заказа.
- **Источник правды — база бота.** В 3x-ui отправляется абсолютный срок и лимиты, поэтому повторная синхронизация безопасна. Если панель недоступна, синхронизация повторяется автоматически.
- **Пробный период** выдаётся один раз на пользователя и только тем, у кого ещё не было подписки.
- **API.** Заголовки `nosniff` и `no-store`, ограничение размера тела запроса, лимит заказов в час.

<a id="start"></a>

## <a><img src="docs/readme/terminal.svg" width="35" alt="" align="absmiddle"></a>Запуск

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

## <a><img src="docs/readme/check.svg" width="35" alt="" align="absmiddle"></a>Тесты

```bash
python -m unittest -v tests.test_vpn   # 16 тестов: initData, продление, Stars, 3x-ui (фейковый сервер), изоляция API
python -m tests.preview preview/       # скриншоты Mini App
```

## <a><img src="docs/readme/folder.svg" width="35" alt="" align="absmiddle"></a>Структура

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

<details>
<summary>Баннер проекта</summary>

<p align="center"><img src="docs/banner.png" width="720" alt="Bubble VPN"></p>

</details>

---

<p align="center">
  <a href="https://t.me/cunemu"><img src="docs/readme/dm-mint.svg" alt="Написать в Telegram" width="222"></a>
</p>

<p align="center">
  <img src="docs/showcase/line.svg" alt="" width="100%">
</p>

<a id="stats"></a>

<details>
<summary><strong>Статистика проекта · языки, коммиты и календарь</strong></summary>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/stargazers"><img src="https://img.shields.io/github/stars/rnsnwk-afk/bubble-vpn-bot?style=flat&amp;label=%D0%B7%D0%B2%D1%91%D0%B7%D0%B4%D1%8B&amp;labelColor=202E3D&amp;color=62edbc" alt="Звёзды GitHub"></a>
  <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/forks"><img src="https://img.shields.io/github/forks/rnsnwk-afk/bubble-vpn-bot?style=flat&amp;label=%D1%84%D0%BE%D1%80%D0%BA%D0%B8&amp;labelColor=202E3D&amp;color=62edbc" alt="Форки GitHub"></a>
  <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/commits/main/"><img src="https://img.shields.io/github/last-commit/rnsnwk-afk/bubble-vpn-bot/main?style=flat&amp;label=%D0%BA%D0%BE%D0%BC%D0%BC%D0%B8%D1%82&amp;labelColor=202E3D&amp;color=62edbc" alt="Последнее изменение в main"></a>
  <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/tree/main"><img src="https://img.shields.io/github/repo-size/rnsnwk-afk/bubble-vpn-bot?style=flat&amp;label=%D1%80%D0%B0%D0%B7%D0%BC%D0%B5%D1%80&amp;labelColor=202E3D&amp;color=62edbc" alt="Размер репозитория"></a>
  <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/releases"><img src="https://img.shields.io/github/downloads/rnsnwk-afk/bubble-vpn-bot/total?style=flat&amp;label=%D0%B7%D0%B0%D0%B3%D1%80%D1%83%D0%B7%D0%BA%D0%B8&amp;labelColor=202E3D&amp;color=62edbc" alt="Загрузки вложений релизов"></a>
  <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/actions"><img src="https://github.com/rnsnwk-afk/bubble-vpn-bot/actions/workflows/pages/pages-build-deployment/badge.svg" alt="Публикация сайта"></a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/bubble-vpn-bot/#stats"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/chart-light.svg"><img src="docs/showcase/chart.svg" alt="11 коммитов в main. Языки проекта — Python, JavaScript, CSS, HTML, Shell" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/bubble-vpn-bot/#stats"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/grid-light.svg"><img src="docs/showcase/grid.svg" alt="Календарь активности. Активных дней — 3, рекорд подряд — 1" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/bubble-vpn-bot/#stats"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/events-light.svg"><img src="docs/showcase/events.svg" alt="Коммиты за последние 30 дней — 11" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/tree/main"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/terminal-light.svg"><img src="docs/showcase/terminal.svg" alt="Клонировать bubble-vpn-bot через Git" width="100%"></picture></a>
</p>

Данные на 19 декабря 2026 г. Учтены коммиты в [основной ветке](https://github.com/rnsnwk-afk/bubble-vpn-bot/commits/main/). Доли языков рассчитаны по объёму кода в GitHub Linguist.

<p align="center">
  <a href="https://rnsnwk-afk.github.io/bubble-vpn-bot/#stats">Статистика на сайте</a> · <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/activity">Активность</a> · <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/actions">Сборки</a> · <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/releases">Релизы</a>
</p>

</details>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/rnsnwk-afk/"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/chase-light.svg"><img src="docs/showcase/chase.svg" alt="Все проекты severom" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/discussions"><img src="docs/showcase/discuss.svg" alt="Обсудить" width="133"></a> &nbsp; <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/releases/tag/showcase-2026.12"><img src="docs/showcase/assets.svg" alt="Оформление" width="161"></a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/rnsnwk-afk/">Портфолио</a> · <a href="https://github.com/rnsnwk-afk/bubble-vpn-bot/releases">Релизы</a> · <a href="LICENSE">Лицензия</a> · <a href="docs/showcase/README.md">Об оформлении</a>
</p>

<p align="center">
  <a href="#top"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/footer-light.svg"><img src="docs/showcase/footer.svg" alt="Наверх" width="100%"></picture></a>
</p>
