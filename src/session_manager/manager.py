"""Telegram user session management via Pyrogram."""

import asyncio
import logging
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from pyrogram import Client
from pyrogram.errors import (
    FloodWait,
    PasswordHashInvalid,
    PhoneCodeExpired,
    PhoneCodeInvalid,
    SessionPasswordNeeded,
)

from src.config import Config
from src.database.database import Database
from src.database.models import SessionModel

logger = logging.getLogger(__name__)


class SessionManager:
    """Manages Pyrogram user sessions with encrypted storage."""

    def __init__(self, config: Config, database: Database):
        self.config = config
        self.db = database
        self._clients: Dict[str, Client] = {}
        self._pending_auth: Dict[int, Dict[str, Any]] = {}
        self._rotation_index = 0
        self._lock = asyncio.Lock()

    async def start_auth(self, user_id: int, phone: str) -> str:
        """Send auth code to phone. Returns status message."""
        phone = phone.strip().replace(" ", "").replace("-", "")
        if not phone.startswith("+"):
            phone = f"+{phone}"

        client = Client(
            name=f"auth_{user_id}",
            api_id=self.config.api_id,
            api_hash=self.config.api_hash,
            in_memory=True,
            workdir=self.config.sessions_dir,
        )
        await client.connect()

        try:
            sent = await client.send_code(phone)
        except FloodWait as e:
            await client.disconnect()
            return f"⏳ FloodWait: подождите {e.value} сек."
        except Exception as e:
            await client.disconnect()
            return f"❌ Ошибка отправки кода: {e}"

        self._pending_auth[user_id] = {
            "phone": phone,
            "phone_code_hash": sent.phone_code_hash,
            "client": client,
            "step": "code",
        }
        return f"📱 Код отправлен на {phone}\n\nОтправьте код из Telegram:"

    async def submit_code(self, user_id: int, code: str) -> str:
        """Submit SMS/Telegram auth code."""
        pending = self._pending_auth.get(user_id)
        if not pending:
            return "❌ Сначала отправьте номер телефона."

        code = code.strip().replace(" ", "").replace("-", "")
        client: Client = pending["client"]

        try:
            await client.sign_in(
                pending["phone"],
                pending["phone_code_hash"],
                code,
            )
        except SessionPasswordNeeded:
            pending["step"] = "password"
            return "🔐 Включена двухфакторная защита.\n\nОтправьте облачный пароль (2FA):"
        except (PhoneCodeInvalid, PhoneCodeExpired) as e:
            return f"❌ Неверный или просроченный код: {e}"
        except Exception as e:
            await self._cleanup_pending(user_id)
            return f"❌ Ошибка авторизации: {e}"

        return await self._finalize_session(user_id, pending)

    async def submit_password(self, user_id: int, password: str) -> str:
        """Submit 2FA cloud password."""
        pending = self._pending_auth.get(user_id)
        if not pending or pending.get("step") != "password":
            return "❌ Пароль не требуется на этом шаге."

        client: Client = pending["client"]
        try:
            await client.check_password(password.strip())
        except PasswordHashInvalid:
            return "❌ Неверный облачный пароль. Попробуйте снова:"
        except Exception as e:
            await self._cleanup_pending(user_id)
            return f"❌ Ошибка: {e}"

        return await self._finalize_session(user_id, pending)

    async def _finalize_session(self, user_id: int, pending: Dict[str, Any]) -> str:
        client: Client = pending["client"]
        phone = pending["phone"]

        try:
            session_string = await client.export_session_string()
            me = await client.get_me()
            await client.disconnect()

            session_data = {
                "session_string": session_string,
                "phone": phone,
                "user_id": me.id,
                "username": me.username,
            }
            session_id = await self.db.create_session(session_data, phone)
            await self._cleanup_pending(user_id)

            name = me.first_name or phone
            return (
                f"✅ Сессия сохранена!\n\n"
                f"👤 {name}\n"
                f"📱 {self._mask_phone(phone)}\n"
                f"🆔 {session_id[:16]}..."
            )
        except Exception as e:
            await self._cleanup_pending(user_id)
            return f"❌ Ошибка сохранения сессии: {e}"

    async def _cleanup_pending(self, user_id: int) -> None:
        pending = self._pending_auth.pop(user_id, None)
        if pending and pending.get("client"):
            try:
                await pending["client"].disconnect()
            except Exception:
                pass

    async def get_client(self, session_id: str) -> Optional[Client]:
        """Get or create Pyrogram client for session."""
        if session_id in self._clients:
            client = self._clients[session_id]
            if client.is_connected:
                return client

        session_data = await self.db.get_session(session_id)
        if not session_data or not session_data.get("session_string"):
            return None

        client = Client(
            name=f"sess_{session_id[:8]}",
            api_id=self.config.api_id,
            api_hash=self.config.api_hash,
            session_string=session_data["session_string"],
            in_memory=True,
            workdir=self.config.sessions_dir,
        )
        await client.start()
        self._clients[session_id] = client
        return client

    async def get_any_client(self) -> Optional[Client]:
        """Get client from any stored session (for parsing)."""
        all_sessions = await self.db.get_all_sessions()
        for session in all_sessions:
            if not session.is_active:
                continue
            client = await self.get_client(session.id)
            if client:
                return client
        return None

    async def get_available_for_invite(self) -> List[SessionModel]:
        """Sessions that can still invite today."""
        sessions = await self.db.get_available_sessions(min_health_score=0.3)
        return [s for s in sessions if s.invitations_remaining > 0]

    async def get_next_invite_session(self) -> Optional[SessionModel]:
        """Round-robin pick next session with remaining invites."""
        available = await self.get_available_for_invite()
        if not available:
            return None

        async with self._lock:
            self._rotation_index %= len(available)
            session = available[self._rotation_index]
            self._rotation_index += 1
        return session

    async def mark_invitation(self, session_id: str, count: int = 1, success: bool = True) -> None:
        await self.db.mark_session_used(session_id, count)
        await self.db.update_session_health(session_id, success)

    async def list_sessions_text(self) -> str:
        sessions = await self.db.get_all_sessions()
        if not sessions:
            return "📭 Нет сохранённых сессий.\n\nДобавьте сессию через меню."

        lines = ["📋 **Сохранённые сессии:**\n"]
        for i, s in enumerate(sessions, 1):
            status = "🟢" if s.can_be_used else "🔴"
            lines.append(
                f"{i}. {status} `{s.phone_masked}` — "
                f"инвайтов сегодня: {s.invitations_today}/{s.max_daily_invitations}, "
                f"здоровье: {int(s.health_score * 100)}%"
            )
        return "\n".join(lines)

    async def get_total_invite_capacity(self) -> int:
        """Total remaining invites across all sessions."""
        sessions = await self.get_available_for_invite()
        return sum(s.invitations_remaining for s in sessions)

    async def disconnect_all(self) -> None:
        for client in self._clients.values():
            try:
                if client.is_connected:
                    await client.stop()
            except Exception:
                pass
        self._clients.clear()

    @staticmethod
    def _mask_phone(phone: str) -> str:
        if len(phone) < 7:
            return phone
        return phone[:4] + "****" + phone[-3:]
