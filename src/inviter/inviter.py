"""Multi-session user invitation via Pyrogram."""

import asyncio
import logging
import time
from typing import Callable, Dict, List, Optional

from pyrogram import Client
from pyrogram.errors import (
    FloodWait,
    PeerFlood,
    UserAlreadyParticipant,
    UserBannedInChannel,
    UserIdInvalid,
    UserNotMutualContact,
    UserPrivacyRestricted,
    UsernameInvalid,
    UsernameNotOccupied,
)
from pyrogram.types import Chat

from src.config import Config
from src.file_handler.handler import FileHandler
from src.models.invite_result import InviteResult
from src.models.user_info import UserInfo
from src.session_manager.manager import SessionManager

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[str, int, int, int, int], None]


class Inviter:
    """Invites users to target chat with session rotation."""

    def __init__(
        self,
        config: Config,
        session_manager: SessionManager,
        file_handler: Optional[FileHandler] = None,
    ):
        self.config = config
        self.sessions = session_manager
        self.files = file_handler or FileHandler()

    async def invite_users(
        self,
        txt_file_path: str,
        target_chat_link: str,
        max_quantity: Optional[int] = None,
        progress: Optional[ProgressCallback] = None,
    ) -> InviteResult:
        start = time.time()
        invited = 0
        failed = 0
        skipped = 0
        sessions_used: List[str] = []
        per_session: Dict[str, int] = {}
        errors: List[str] = []

        file_result = await self.files.process_input_file(txt_file_path)
        if not file_result["success"]:
            return InviteResult.create_failure([file_result.get("error", "Ошибка файла")], time.time() - start)

        users: List[UserInfo] = file_result["users"]
        users = [u for u in users if u.can_be_added and not u.is_bot]
        skipped = file_result["total_users"] - len(users)

        if max_quantity is None:
            capacity = await self.sessions.get_total_invite_capacity()
            max_quantity = min(len(users), capacity) if capacity > 0 else len(users)
        else:
            max_quantity = min(max_quantity, len(users))

        if max_quantity <= 0:
            return InviteResult.create_failure(
                ["Нет пользователей для инвайта или исчерпан лимит сессий."],
                time.time() - start,
            )

        users = users[:max_quantity]
        total = len(users)

        if progress:
            await progress("Подготовка...", 0, total, invited, failed)

        current_session = await self.sessions.get_next_invite_session()
        if not current_session:
            return InviteResult.create_failure(
                ["Нет доступных сессий. Добавьте сессии или дождитесь сброса лимита."],
                time.time() - start,
            )

        client = await self.sessions.get_client(current_session.id)
        if not client:
            return InviteResult.create_failure(["Не удалось подключить сессию."], time.time() - start)

        try:
            target_chat = await self._resolve_chat(client, target_chat_link)
        except Exception as e:
            return InviteResult.create_failure([f"Не удалось открыть целевой чат: {e}"], time.time() - start)

        session_invites = 0
        session_id = current_session.id
        sessions_used.append(session_id)
        per_session[session_id] = 0

        for i, user in enumerate(users):
            if session_invites >= self.config.daily_invite_limit:
                current_session = await self.sessions.get_next_invite_session()
                if not current_session:
                    errors.append(f"Все сессии исчерпали лимит на позиции {i + 1}/{total}")
                    skipped += total - i
                    break

                session_id = current_session.id
                if session_id not in sessions_used:
                    sessions_used.append(session_id)
                client = await self.sessions.get_client(session_id)
                if not client:
                    failed += 1
                    continue
                session_invites = per_session.get(session_id, 0)
                if progress:
                    await progress(
                        f"🔄 Смена аккаунта → {current_session.phone_masked}",
                        i,
                        total,
                        invited,
                        failed,
                    )

            user_id = await self._resolve_user_id(client, user)
            if not user_id:
                failed += 1
                errors.append(f"Не найден: {user.username or user.user_id}")
                continue

            success = await self._invite_one(client, target_chat, user_id, errors)
            if success:
                invited += 1
                session_invites += 1
                per_session[session_id] = session_invites
                await self.sessions.mark_invitation(session_id, 1, True)
            else:
                failed += 1
                await self.sessions.mark_invitation(session_id, 0, False)

            if progress:
                await progress(
                    f"Инвайт: {i + 1}/{total} | ✅ {invited} | ❌ {failed}",
                    i + 1,
                    total,
                    invited,
                    failed,
                )

            await asyncio.sleep(self.config.invite_delay)

        duration = time.time() - start
        return InviteResult.create_success(
            invited=invited,
            failed=failed,
            skipped=skipped,
            sessions_used=sessions_used,
            invitations_per_session=per_session,
            error_messages=errors[:20],
            duration=duration,
        )

    async def _invite_one(
        self,
        client: Client,
        chat: Chat,
        user_id: int,
        errors: List[str],
    ) -> bool:
        retries = 3
        for attempt in range(retries):
            try:
                await client.add_chat_members(chat.id, user_id)
                return True
            except UserAlreadyParticipant:
                return True
            except UserPrivacyRestricted:
                errors.append(f"Privacy: {user_id}")
                return False
            except UserNotMutualContact:
                errors.append(f"Not mutual: {user_id}")
                return False
            except UserBannedInChannel:
                errors.append(f"Banned: {user_id}")
                return False
            except UserIdInvalid:
                return False
            except PeerFlood:
                errors.append("PeerFlood — аккаунт ограничен")
                return False
            except FloodWait as e:
                if attempt < retries - 1:
                    await asyncio.sleep(min(e.value, 60))
                    continue
                errors.append(f"FloodWait {e.value}s")
                return False
            except Exception as e:
                errors.append(str(e))
                return False
        return False

    async def _resolve_user_id(self, client: Client, user: UserInfo) -> Optional[int]:
        if user.user_id and user.user_id > 0 and user.user_id < 10**12:
            if user.username:
                try:
                    resolved = await client.get_users(user.username)
                    return resolved.id
                except (UsernameInvalid, UsernameNotOccupied):
                    pass
            try:
                await client.get_users(user.user_id)
                return user.user_id
            except Exception:
                pass
        if user.username:
            try:
                resolved = await client.get_users(user.username)
                return resolved.id
            except Exception:
                return None
        return None

    async def _resolve_chat(self, client: Client, chat_link: str) -> Chat:
        link = chat_link.strip()
        for prefix in ("https://t.me/", "http://t.me/", "t.me/"):
            if link.startswith(prefix):
                link = link[len(prefix):]
                break
        link = link.split("?")[0].strip("/")
        return await client.get_chat(link if not link.startswith("+") else chat_link)
