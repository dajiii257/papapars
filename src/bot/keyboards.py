"""Inline keyboard builders for bot menus."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from src.parser.parser import MEMBER_QUANTITIES, MESSAGE_LIMITS

CB_MAIN = "m:main"
CB_PARSE = "m:parse"
CB_PARSE_MEMBERS = "m:parse_members"
CB_PARSE_MSG = "m:parse_msg"
CB_INVITE = "m:invite"
CB_SESSIONS = "m:sessions"
CB_SESS_ADD = "sess:add"
CB_SESS_LIST = "sess:list"
CB_BACK = "m:back"


def back_button(parent: str = CB_MAIN) -> InlineKeyboardButton:
    return InlineKeyboardButton(text="⬅️ Назад", callback_data=parent)


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔍 Парсинг", callback_data=CB_PARSE)],
        [InlineKeyboardButton(text="📨 Инвайтинг", callback_data=CB_INVITE)],
        [InlineKeyboardButton(text="👤 Сессии", callback_data=CB_SESSIONS)],
    ])


def parse_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👥 По кол-ву участников", callback_data=CB_PARSE_MEMBERS)],
        [InlineKeyboardButton(text="💬 По сообщениям (закрытые чаты)", callback_data=CB_PARSE_MSG)],
        [back_button(CB_MAIN)],
    ])


def member_quantity_menu() -> InlineKeyboardMarkup:
    rows = []
    row = []
    for qty in MEMBER_QUANTITIES:
        row.append(InlineKeyboardButton(text=str(qty), callback_data=f"p:qty:{qty}"))
        if len(row) == 3:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([back_button(CB_PARSE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def message_limit_menu() -> InlineKeyboardMarkup:
    rows = []
    for limit in MESSAGE_LIMITS:
        label = f"{limit:,}".replace(",", " ")
        rows.append([InlineKeyboardButton(text=f"📨 {label} сообщений", callback_data=f"pm:{limit}")])
    rows.append([InlineKeyboardButton(text="♾ Все сообщения", callback_data="pm:all")])
    rows.append([back_button(CB_PARSE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def invite_menu(capacity: int = 0) -> InlineKeyboardMarkup:
    cap_text = f"🚀 Максимум ({capacity})" if capacity > 0 else "🚀 Максимум"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=cap_text, callback_data="i:max")],
        [InlineKeyboardButton(text="✏️ Указать количество", callback_data="i:custom")],
        [back_button(CB_MAIN)],
    ])


def sessions_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить сессию", callback_data=CB_SESS_ADD)],
        [InlineKeyboardButton(text="📋 Список сессий", callback_data=CB_SESS_LIST)],
        [back_button(CB_MAIN)],
    ])


def cancel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data=CB_MAIN)],
    ])
