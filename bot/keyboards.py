from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup as Kb
from aiogram.types import WebAppInfo

from bot.ui import SUCCESS, btn, markup


def open_app(url: str, label: str = "Открыть приложение") -> Kb | None:
    if not url:
        return None
    return markup([btn(label, "🚀", style=SUCCESS, web_app=WebAppInfo(url=f"{url}/app/"))])
