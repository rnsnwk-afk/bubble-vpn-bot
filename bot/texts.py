from __future__ import annotations

from datetime import datetime
from html import escape
from typing import Any

from bot.ui import LINE, e

METHOD = {"stars": "Telegram Stars", "sbp": "СБП", "crypto": "CryptoBot"}


def h(t: Any) -> str:
    return escape(str(t or ""), quote=False)


def amount(o: Any) -> str:
    return f"{o['amount']} ⭐" if o["method"] == "stars" else f"{o['amount']} ₽"


def welcome(cfg: Any, name: str, user: Any) -> str:
    if user and user["expires_at"] > datetime.now().timestamp():
        status = f"{e('✅')} Подписка активна до <b>{datetime.fromtimestamp(user['expires_at']):%d.%m.%Y}</b>"
    else:
        status = f"{e('🎁')} Попробуй <b>{cfg.trial_days} дня бесплатно</b>, без карты"
    return (f"{e('🛡')} <b>{h(cfg.brand)}</b>\n<i>быстрый VPN прямо из Telegram</i>\n{LINE}\n"
            f"Привет, <b>{h(name)}</b>! {e('👋')}\n\n"
            f"{e('⚡')} VLESS Reality: стабильно работает там, где другие VPN блокируют\n"
            f"{e('📱')} iPhone, Android, Windows, macOS: подключение в одно нажатие\n"
            f"{e('🔒')} Без логов и без лимита скорости\n\n{status}\n\n"
            f"Всё управление в приложении {e('👇')}")


NO_WEBAPP = (f"{e('⚠️')} Приложение временно недоступно. Попробуй через пару минут, "
             f"а если не заработает, напиши в поддержку.")


def invoice_title(brand: str, plan: dict) -> str:
    return f"{brand} · {plan['title']}"[:32]


def invoice_desc(plan: dict) -> str:
    traffic = "безлимитный трафик" if not plan.get("gb") else f"{plan['gb']} ГБ"
    return f"Подписка на {plan['days']} дн., {traffic}, до {plan.get('devices', 3)} устройств"


def paid(o: Any, user: Any, cfg: Any) -> str:
    until = datetime.fromtimestamp(user["expires_at"]).strftime("%d.%m.%Y")
    return (f"{e('🎉')} <b>Оплата прошла!</b>\n{LINE}\n"
            f"+{o['days']} дней · {amount(o)} · {METHOD[o['method']]}\n"
            f"{e('📅')} Подписка активна до <b>{until}</b>\n\n"
            f"Открой приложение, чтобы подключиться {e('👇')}")


def expiring(tag: str) -> str:
    return {
        "3": f"{e('⏳')} <b>Подписка закончится через 3 дня.</b>\nПродли заранее, чтобы VPN не отключился в неудобный момент.",
        "1": f"{e('⚠️')} <b>Подписка закончится завтра.</b>\nПродление занимает полминуты.",
        "0": f"{e('🔒')} <b>Подписка закончилась</b>, VPN отключён.\nПродли, и он заработает сразу: настройки менять не нужно.",
    }[tag]


def admin_sale(o: Any, user: Any) -> str:
    who = f"@{h(user['username'])}" if user["username"] else f"<code>{o['user_id']}</code>"
    return f"{e('💰')} <b>Оплата #{o['id']}</b>: {who} · {h(o['plan_id'])} · {amount(o)} · {METHOD[o['method']]}"


def admin_unmatched(user_id: int, total: int, charge: str) -> str:
    return (f"{e('⚠️')} <b>Платёж Stars без заказа</b>\nОт <code>{user_id}</code>, {total} ⭐\n"
            f"charge: <code>{h(charge)}</code>. Проверь и при необходимости верни.")


def admin(st: dict, cfg: Any, vpn: str) -> str:
    m = st["month"]
    stars = m.get("stars", (0, 0))
    rub = (m.get("sbp", (0, 0))[1] or 0) + (m.get("crypto", (0, 0))[1] or 0)
    n = sum(v[0] for v in m.values())
    return (f"{e('⚙️')} <b>{h(cfg.brand)} · админ</b>\n{LINE}\n"
            f"Панель: <b>{'3x-ui' if vpn == 'xui' else '🧪 демо'}</b>\n"
            f"{e('👥')} Пользователей: <b>{st['users']}</b> · активных подписок: <b>{st['active']}</b>\n"
            f"{e('🎁')} Пробных периодов: <b>{st['trials']}</b>\n\n"
            f"<b>За 30 дней:</b> {n} оплат · {stars[1] or 0} ⭐ · {rub} ₽")
