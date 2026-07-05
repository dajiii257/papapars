"""Telegram bot handlers (aiogram 3)."""

import asyncio
import logging
import os
from datetime import datetime
from typing import Optional

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    Message,
)

from src.bot.keyboards import (
    CB_INVITE,
    CB_MAIN,
    CB_PARSE,
    CB_PARSE_MEMBERS,
    CB_PARSE_MSG,
    CB_SESS_ADD,
    CB_SESS_LIST,
    CB_SESSIONS,
    cancel_keyboard,
    invite_menu,
    main_menu,
    member_quantity_menu,
    message_limit_menu,
    parse_menu,
    sessions_menu,
)
from src.bot.states import BotStates
from src.config import Config
from src.database.database import Database
from src.inviter.inviter import Inviter
from src.parser.parser import Parser
from src.session_manager.manager import SessionManager

logger = logging.getLogger(__name__)

router = Router()

# Shared services (set in setup_bot)
_config: Optional[Config] = None
_db: Optional[Database] = None
_sessions: Optional[SessionManager] = None
_parser: Optional[Parser] = None
_inviter: Optional[Inviter] = None


def setup_services(
    config: Config,
    db: Database,
    sessions: SessionManager,
    parser: Parser,
    inviter: Inviter,
) -> None:
    global _config, _db, _sessions, _parser, _inviter
    _config = config
    _db = db
    _sessions = sessions
    _parser = parser
    _inviter = inviter


def _ts() -> str:
    return datetime.now().strftime("%H:%M:%S")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "🤖 **Parser + Inviter Bot**\n\n"
        "Парсинг пользователей из чатов и массовый инвайт "
        "с ротацией аккаунтов.\n\n"
        "Выберите действие:",
        reply_markup=main_menu(),
        parse_mode="Markdown",
    )


@router.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("📋 Главное меню:", reply_markup=main_menu())


@router.callback_query(F.data == CB_MAIN)
async def cb_main(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "📋 **Главное меню**\n\nВыберите действие:",
        reply_markup=main_menu(),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data == CB_PARSE)
async def cb_parse(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "🔍 **Парсинг**\n\n"
        "• **По участникам** — для открытых чатов\n"
        "• **По сообщениям** — для закрытых чатов (уникальные авторы)",
        reply_markup=parse_menu(),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data == CB_PARSE_MEMBERS)
async def cb_parse_members(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(BotStates.waiting_parse_link_members)
    await callback.message.edit_text(
        "👥 **Парсинг по участникам**\n\n"
        "1️⃣ Отправьте ссылку на чат (t.me/...)\n"
        "2️⃣ Затем выберите количество",
        reply_markup=member_quantity_menu(),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data == CB_PARSE_MSG)
async def cb_parse_msg(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(BotStates.waiting_parse_link_messages)
    await callback.message.edit_text(
        "💬 **Парсинг по сообщениям**\n\n"
        "1️⃣ Отправьте ссылку на чат\n"
        "2️⃣ Затем выберите лимит сообщений\n\n"
        "_Бот собирает уникальных авторов сообщений — "
        "работает даже в закрытых чатах._",
        reply_markup=message_limit_menu(),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("p:qty:"))
async def cb_member_qty(callback: CallbackQuery, state: FSMContext) -> None:
    qty = int(callback.data.split(":")[-1])
    data = await state.get_data()
    chat_link = data.get("chat_link")

    if not chat_link:
        await state.update_data(pending_qty=qty)
        await state.set_state(BotStates.waiting_parse_link_members)
        await callback.answer("Сначала отправьте ссылку на чат", show_alert=True)
        await callback.message.edit_text(
            f"👥 Выбрано: **{qty}** участников\n\n"
            "📎 Отправьте ссылку на чат:",
            reply_markup=cancel_keyboard(),
            parse_mode="Markdown",
        )
        return

    await callback.answer()
    await _run_member_parse(callback.message, state, chat_link, qty)


@router.callback_query(F.data.startswith("pm:"))
async def cb_msg_limit(callback: CallbackQuery, state: FSMContext) -> None:
    limit_str = callback.data.split(":")[-1]
    limit = None if limit_str == "all" else int(limit_str)
    data = await state.get_data()
    chat_link = data.get("chat_link")

    if not chat_link:
        await state.update_data(pending_msg_limit=limit_str)
        await state.set_state(BotStates.waiting_parse_link_messages)
        label = "все сообщения" if limit is None else f"{limit:,}".replace(",", " ")
        await callback.answer("Сначала отправьте ссылку на чат", show_alert=True)
        await callback.message.edit_text(
            f"💬 Выбрано: **{label}**\n\n"
            "📎 Отправьте ссылку на чат:",
            reply_markup=cancel_keyboard(),
            parse_mode="Markdown",
        )
        return

    await callback.answer()
    await _run_message_parse(callback.message, state, chat_link, limit)


@router.message(BotStates.waiting_parse_link_members, F.text)
async def on_parse_link_members(message: Message, state: FSMContext) -> None:
    link = message.text.strip()
    await state.update_data(chat_link=link)
    data = await state.get_data()

    if pending_qty := data.get("pending_qty"):
        await state.update_data(pending_qty=None)
        await _run_member_parse(message, state, link, pending_qty)
        return

    await message.answer(
        f"✅ Чат: `{link}`\n\nВыберите количество участников:",
        reply_markup=member_quantity_menu(),
        parse_mode="Markdown",
    )


@router.message(BotStates.waiting_parse_link_messages, F.text)
async def on_parse_link_messages(message: Message, state: FSMContext) -> None:
    link = message.text.strip()
    await state.update_data(chat_link=link)
    data = await state.get_data()

    if pending := data.get("pending_msg_limit"):
        await state.update_data(pending_msg_limit=None)
        limit = None if pending == "all" else int(pending)
        await _run_message_parse(message, state, link, limit)
        return

    await message.answer(
        f"✅ Чат: `{link}`\n\nВыберите лимит сообщений:",
        reply_markup=message_limit_menu(),
        parse_mode="Markdown",
    )


async def _run_member_parse(message: Message, state: FSMContext, link: str, qty: int) -> None:
    status_msg = await message.answer(
        f"⏳ [{_ts()}] Запуск парсинга **{qty}** участников...\n"
        f"📎 `{link}`",
        parse_mode="Markdown",
    )

    last_update = 0.0
    start_time = asyncio.get_event_loop().time()

    async def progress(text: str, current: int, total: int, dups: int) -> None:
        nonlocal last_update
        now = asyncio.get_event_loop().time()
        if now - last_update < 1.5 and current < total:
            return
        last_update = now
        
        # Расчет процентов и полоски
        pct = int(current / total * 100) if total > 0 else 0
        bar_length = 20
        filled = int(bar_length * pct / 100)
        bar = "▓" * filled + "░" * (bar_length - filled)
        
        # Оценка оставшегося времени
        elapsed = now - start_time
        if current > 0 and elapsed > 0:
            rate = current / elapsed
            remaining = (total - current) / rate if rate > 0 else 0
            eta_str = f"⏱ ~{int(remaining)}с"
        else:
            eta_str = "⏱ ~--"
        
        try:
            await status_msg.edit_text(
                f"⏳ [{_ts()}] {text}\n\n"
                f"📊 **{current}/{total}** ({pct}%)\n"
                f"│{bar}│\n"
                f"🔄 Дубликатов: **{dups}**\n"
                f"{eta_str}",
                parse_mode="Markdown",
            )
        except Exception:
            pass

    result = await _parser.parse_by_members(link, qty, progress=progress)

    await state.clear()
    await _send_parse_result(message, status_msg, result)


async def _run_message_parse(
    message: Message, state: FSMContext, link: str, limit: Optional[int]
) -> None:
    label = "все сообщения" if limit is None else str(limit)
    status_msg = await message.answer(
        f"⏳ [{_ts()}] Парсинг по сообщениям ({label})...\n"
        f"📎 `{link}`",
        parse_mode="Markdown",
    )

    last_update = 0.0
    start_time = asyncio.get_event_loop().time()

    async def progress(text: str, current: int, total: int, dups: int) -> None:
        nonlocal last_update
        now = asyncio.get_event_loop().time()
        if now - last_update < 1.5:
            return
        last_update = now
        
        # Для парсинга по сообщениям total может быть 0 (все сообщения)
        if total and total > 0:
            pct = int(current / total * 100)
            bar_length = 20
            filled = int(bar_length * pct / 100)
            bar = "▓" * filled + "░" * (bar_length - filled)
            
            elapsed = now - start_time
            if current > 0 and elapsed > 0:
                rate = current / elapsed
                remaining = (total - current) / rate if rate > 0 else 0
                eta_str = f"⏱ ~{int(remaining)}с"
            else:
                eta_str = "⏱ ~--"
            
            progress_text = f"📊 **{current}/{total}** ({pct}%)\n│{bar}│\n{eta_str}"
        else:
            progress_text = f"👤 Уникальных: **{current}**"
        
        try:
            await status_msg.edit_text(
                f"⏳ [{_ts()}] {text}\n\n"
                f"{progress_text}\n"
                f"🔄 Дубликатов: **{dups}**",
                parse_mode="Markdown",
            )
        except Exception:
            pass

    result = await _parser.parse_by_messages(link, limit, progress=progress)

    await state.clear()
    await _send_parse_result(message, status_msg, result)


async def _send_parse_result(message: Message, status_msg: Message, result) -> None:
    if result.success:
        cannot_add = sum(1 for u in result.users if not u.can_be_added)
        can_add = result.unique_users - cannot_add
        
        text = (
            f"✅ [{_ts()}] **Парсинг завершён!**\n\n"
            f"👤 Уникальных: **{result.unique_users}**\n"
            f"📥 Всего обработано: **{result.total_parsed}**\n"
            f"🔄 Дубликатов: **{result.duplicates_skipped}**\n"
            f"✅ Можно добавить: **{can_add}**\n"
            f"🚫 Нельзя добавить: **{cannot_add}**\n"
            f"⏱ Время: **{result.duration:.1f}** сек"
        )
        if result.error_message:
            text += f"\n\n⚠️ {result.error_message}"

        await status_msg.edit_text(text, parse_mode="Markdown")

        if result.file_path and os.path.exists(result.file_path):
            caption = (
                f"📊 **Отчет парсинга**\n\n"
                f"✅ Уникальных: {result.unique_users}\n"
                f"🔄 Дубликатов: {result.duplicates_skipped}\n"
                f"✅ Можно добавить: {can_add}\n"
                f"🚫 Нельзя добавить: {cannot_add}\n"
                f"⏱ Время: {result.duration:.1f} сек"
            )
            await message.answer_document(
                FSInputFile(result.file_path),
                caption=caption,
                parse_mode="Markdown",
            )
        await message.answer("📋 Главное меню:", reply_markup=main_menu())
    else:
        await status_msg.edit_text(
            f"❌ [{_ts()}] Ошибка парсинга:\n\n{result.error_message}",
            reply_markup=main_menu(),
        )


# ── Inviter ──────────────────────────────────────────────────────────

@router.callback_query(F.data == CB_INVITE)
async def cb_invite(callback: CallbackQuery, state: FSMContext) -> None:
    capacity = await _sessions.get_total_invite_capacity()
    await state.set_state(BotStates.waiting_invite_file)
    await callback.message.edit_text(
        "📨 **Инвайтинг**\n\n"
        "1️⃣ Отправьте **.txt файл** с пользователями\n"
        "2️⃣ Затем ссылку на целевой чат\n"
        "3️⃣ Выберите количество\n\n"
        f"💡 Доступно инвайтов сегодня: **{capacity}** "
        f"(по { _config.daily_invite_limit } на аккаунт)",
        reply_markup=invite_menu(capacity),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.message(BotStates.waiting_invite_file, F.document)
async def on_invite_file(message: Message, state: FSMContext) -> None:
    doc = message.document
    if not doc.file_name.endswith(".txt"):
        await message.answer("❌ Нужен файл .txt", reply_markup=cancel_keyboard())
        return

    os.makedirs(_config.output_dir, exist_ok=True)
    file_path = os.path.join(_config.output_dir, f"invite_input_{message.from_user.id}_{doc.file_name}")

    await message.bot.download(doc, destination=file_path)
    await state.update_data(invite_file=file_path)
    await state.set_state(BotStates.waiting_invite_link)

    await message.answer(
        f"✅ Файл получен: `{doc.file_name}`\n\n"
        "📎 Отправьте ссылку на **целевой чат**:",
        reply_markup=cancel_keyboard(),
        parse_mode="Markdown",
    )


@router.message(BotStates.waiting_invite_link, F.text)
async def on_invite_link(message: Message, state: FSMContext) -> None:
    link = message.text.strip()
    await state.update_data(invite_link=link)
    capacity = await _sessions.get_total_invite_capacity()

    await message.answer(
        f"✅ Целевой чат: `{link}`\n\n"
        f"💡 Максимум доступно: **{capacity}** инвайтов",
        reply_markup=invite_menu(capacity),
        parse_mode="Markdown",
    )


@router.callback_query(F.data == "i:max")
async def cb_invite_max(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    file_path = data.get("invite_file")
    link = data.get("invite_link")

    if not file_path or not link:
        await callback.answer("Сначала отправьте файл и ссылку", show_alert=True)
        return

    await callback.answer()
    await _run_invite(callback.message, state, file_path, link, max_quantity=None)


@router.callback_query(F.data == "i:custom")
async def cb_invite_custom(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(BotStates.waiting_invite_custom_qty)
    await callback.message.edit_text(
        "✏️ Введите количество пользователей для инвайта:",
        reply_markup=cancel_keyboard(),
    )
    await callback.answer()


@router.message(BotStates.waiting_invite_custom_qty, F.text)
async def on_invite_custom_qty(message: Message, state: FSMContext) -> None:
    try:
        qty = int(message.text.strip())
        if qty <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Введите положительное число")
        return

    data = await state.get_data()
    file_path = data.get("invite_file")
    link = data.get("invite_link")

    if not file_path or not link:
        await message.answer("❌ Сначала отправьте файл и ссылку", reply_markup=main_menu())
        await state.clear()
        return

    await _run_invite(message, state, file_path, link, max_quantity=qty)


async def _run_invite(
    message: Message,
    state: FSMContext,
    file_path: str,
    link: str,
    max_quantity: Optional[int],
) -> None:
    label = "максимум" if max_quantity is None else str(max_quantity)
    status_msg = await message.answer(
        f"⏳ [{_ts()}] Инвайтинг ({label})...\n"
        f"📎 `{link}`",
        parse_mode="Markdown",
    )

    last_update = 0.0
    start_time = asyncio.get_event_loop().time()

    async def progress(text: str, current: int, total: int, ok: int, fail: int) -> None:
        nonlocal last_update
        now = asyncio.get_event_loop().time()
        if now - last_update < 1.5 and current < total:
            return
        last_update = now
        
        # Расчет процентов и полоски
        pct = int(current / total * 100) if total > 0 else 0
        bar_length = 20
        filled = int(bar_length * pct / 100)
        bar = "▓" * filled + "░" * (bar_length - filled)
        
        # Оценка оставшегося времени
        elapsed = now - start_time
        if current > 0 and elapsed > 0:
            rate = current / elapsed
            remaining = (total - current) / rate if rate > 0 else 0
            eta_str = f"⏱ ~{int(remaining)}с"
        else:
            eta_str = "⏱ ~--"
        
        try:
            await status_msg.edit_text(
                f"⏳ [{_ts()}] {text}\n\n"
                f"📊 **{current}/{total}** ({pct}%)\n"
                f"│{bar}│\n"
                f"✅ Успешно: **{ok}** | ❌ Ошибок: **{fail}**\n"
                f"{eta_str}",
                parse_mode="Markdown",
            )
        except Exception:
            pass

    result = await _inviter.invite_users(file_path, link, max_quantity, progress=progress)
    await state.clear()

    if result.success or result.invited > 0:
        text = (
            f"✅ [{_ts()}] **Инвайтинг завершён!**\n\n"
            f"✅ Приглашено: **{result.invited}**\n"
            f"❌ Ошибок: **{result.failed}**\n"
            f"⏭ Пропущено: **{result.skipped}**\n"
            f"👤 Сессий использовано: **{len(result.sessions_used)}**\n"
            f"⏱ Время: **{result.duration:.1f}** сек"
        )
        if result.error_messages:
            text += f"\n\n⚠️ Примеры ошибок:\n" + "\n".join(f"• {e}" for e in result.error_messages[:5])
        await status_msg.edit_text(text, parse_mode="Markdown")
    else:
        errors = "\n".join(result.error_messages[:3]) if result.error_messages else "Неизвестная ошибка"
        await status_msg.edit_text(
            f"❌ [{_ts()}] Инвайтинг не выполнен:\n\n{errors}",
            parse_mode="Markdown",
        )

    await message.answer("📋 Главное меню:", reply_markup=main_menu())


# ── Sessions ─────────────────────────────────────────────────────────

@router.callback_query(F.data == CB_SESSIONS)
async def cb_sessions(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "👤 **Управление сессиями**\n\n"
        "Сессии — это ваши Telegram-аккаунты для парсинга и инвайта.\n"
        "Каждый аккаунт может пригласить до 50 человек в день.",
        reply_markup=sessions_menu(),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data == CB_SESS_ADD)
async def cb_sess_add(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(BotStates.waiting_phone)
    await callback.message.edit_text(
        "➕ **Добавление сессии**\n\n"
        "📱 Отправьте номер телефона в формате:\n"
        "`+79001234567`",
        reply_markup=cancel_keyboard(),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data == CB_SESS_LIST)
async def cb_sess_list(callback: CallbackQuery) -> None:
    text = await _sessions.list_sessions_text()
    await callback.message.edit_text(
        text,
        reply_markup=sessions_menu(),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.message(BotStates.waiting_phone, F.text)
async def on_phone(message: Message, state: FSMContext) -> None:
    phone = message.text.strip()
    status = await message.answer(f"⏳ [{_ts()}] Отправка кода...")
    result = await _sessions.start_auth(message.from_user.id, phone)

    if "Код отправлен" in result:
        await state.set_state(BotStates.waiting_code)
    else:
        await state.clear()

    await status.edit_text(result, reply_markup=cancel_keyboard() if "Код" in result else main_menu())


@router.message(BotStates.waiting_code, F.text)
async def on_code(message: Message, state: FSMContext) -> None:
    status = await message.answer(f"⏳ [{_ts()}] Проверка кода...")
    result = await _sessions.submit_code(message.from_user.id, message.text.strip())

    if "облачный пароль" in result.lower() or "2fa" in result.lower():
        await state.set_state(BotStates.waiting_password)
        await status.edit_text(result, reply_markup=cancel_keyboard())
    elif "Сессия сохранена" in result:
        await state.clear()
        await status.edit_text(result, reply_markup=sessions_menu())
    else:
        if "Ошибка" in result and "Неверный" not in result:
            await state.clear()
        await status.edit_text(result, reply_markup=cancel_keyboard() if "Неверный" in result else main_menu())


@router.message(BotStates.waiting_password, F.text)
async def on_password(message: Message, state: FSMContext) -> None:
    status = await message.answer(f"⏳ [{_ts()}] Проверка пароля...")
    result = await _sessions.submit_password(message.from_user.id, message.text.strip())

    if "Сессия сохранена" in result:
        await state.clear()
        await status.edit_text(result, reply_markup=sessions_menu())
    else:
        if "Ошибка" in result and "Неверный" not in result:
            await state.clear()
        await status.edit_text(result, reply_markup=cancel_keyboard() if "Неверный" in result else main_menu())


def create_dispatcher() -> Dispatcher:
    dp = Dispatcher()
    dp.include_router(router)
    return dp
