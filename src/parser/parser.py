"""Chat member and message parsing via Pyrogram."""

import asyncio
import logging
import time
from datetime import datetime
from typing import Callable, Dict, List, Optional, Set

from pyrogram import Client
from pyrogram.enums import ChatMemberStatus, ChatType
from pyrogram.errors import (
    ChannelPrivate,
    ChatAdminRequired,
    FloodWait,
    PeerIdInvalid,
    UsernameInvalid,
    UsernameNotOccupied,
)
from pyrogram.types import Chat, User

from src.config import Config
from src.file_handler.handler import FileHandler
from src.models.parse_result import ParseResult
from src.models.user_info import UserInfo
from src.session_manager.manager import SessionManager

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[str, int, int, int], None]

MEMBER_QUANTITIES = [100, 300, 500, 700, 1000, 1500, 2000, 2500, 3000, 3500, 4000, 4500, 5000]
MESSAGE_LIMITS = [5000, 10000, 20000, 50000]


class Parser:
    """Parses users from Telegram chats."""

    def __init__(
        self,
        config: Config,
        session_manager: SessionManager,
        file_handler: Optional[FileHandler] = None,
    ):
        self.config = config
        self.sessions = session_manager
        self.files = file_handler or FileHandler()
        self._seen_ids: Set[int] = set()
        self._duplicates = 0
        self._total_parsed = 0

    async def parse_by_members(
        self,
        chat_link: str,
        quantity: int,
        progress: Optional[ProgressCallback] = None,
        check_addable: bool = True,
    ) -> ParseResult:
        start = time.time()
        self._reset_counters()

        client = await self.sessions.get_any_client()
        if not client:
            return ParseResult.create_failure(
                "Нет активных сессий. Добавьте сессию в меню «Сессии».",
                time.time() - start,
            )

        try:
            chat = await self._resolve_chat(client, chat_link)
            users: List[UserInfo] = []

            if progress:
                await progress("Подключение к чату...", 0, quantity, 0)

            try:
                async for member in client.get_chat_members(chat.id):
                    if len(users) >= quantity:
                        break

                    user = member.user
                    if not user or user.is_bot or user.is_deleted:
                        continue

                    info = self._user_to_info(user, chat_link)
                    if self._add_unique(info, users):
                        if check_addable:
                            info.can_be_added = await self._check_can_add(client, chat, user.id)
                        if progress:
                            await progress(
                                f"Парсинг участников: {len(users)}/{quantity}",
                                len(users),
                                quantity,
                                self._duplicates,
                            )
                        await asyncio.sleep(self.config.parse_batch_delay)

            except ChatAdminRequired:
                return ParseResult.create_failure(
                    "Нет доступа к списку участников. Используйте парсинг по сообщениям.",
                    time.time() - start,
                )

            if not users:
                return ParseResult.create_failure(
                    "Не удалось получить участников. Чат закрыт или пуст.",
                    time.time() - start,
                )

            return await self._finalize(users, chat_link, start, quantity)

        except Exception as e:
            logger.exception("parse_by_members failed")
            return ParseResult.create_failure(str(e), time.time() - start)

    async def parse_by_messages(
        self,
        chat_link: str,
        message_limit: Optional[int],
        progress: Optional[ProgressCallback] = None,
        check_addable: bool = True,
    ) -> ParseResult:
        """Parse users from chat messages. message_limit=None means all messages."""
        start = time.time()
        self._reset_counters()

        client = await self.sessions.get_any_client()
        if not client:
            return ParseResult.create_failure(
                "Нет активных сессий. Добавьте сессию в меню «Сессии».",
                time.time() - start,
            )

        try:
            chat = await self._resolve_chat(client, chat_link)
            users: List[UserInfo] = []
            messages_processed = 0
            limit_label = "все" if message_limit is None else str(message_limit)

            if progress:
                await progress(f"Сканирование сообщений (лимит: {limit_label})...", 0, message_limit or 0, 0)

            async for message in client.get_chat_history(chat.id):
                if message_limit is not None and messages_processed >= message_limit:
                    break

                messages_processed += 1
                sender = message.from_user
                if not sender or sender.is_bot or sender.is_deleted:
                    continue

                info = self._user_to_info(sender, chat_link)
                if self._add_unique(info, users):
                    if check_addable and len(users) % 50 == 0:
                        info.can_be_added = await self._check_can_add(client, chat, sender.id)

                    if progress and (messages_processed % 100 == 0 or len(users) % 50 == 0):
                        target = message_limit or messages_processed
                        await progress(
                            f"Сообщений: {messages_processed} | Юзеров: {len(users)}",
                            len(users),
                            target,
                            self._duplicates,
                        )

                if messages_processed % 200 == 0:
                    await asyncio.sleep(0.1)

            if not users:
                return ParseResult.create_failure(
                    "Не найдено пользователей в сообщениях.",
                    time.time() - start,
                )

            if check_addable:
                if progress:
                    await progress("Проверка возможности добавления...", len(users), len(users), self._duplicates)
                await self._batch_check_addable(client, chat, users, progress)

            return await self._finalize(users, chat_link, start, len(users))

        except FloodWait as e:
            await asyncio.sleep(e.value)
            return await self.parse_by_messages(chat_link, message_limit, progress, check_addable)
        except Exception as e:
            logger.exception("parse_by_messages failed")
            return ParseResult.create_failure(str(e), time.time() - start)

    async def _finalize(
        self,
        users: List[UserInfo],
        chat_link: str,
        start: float,
        requested: int,
    ) -> ParseResult:
        result = await self.files.generate_output_file(
            users=users,
            source_chat=chat_link,
            output_dir=self.config.output_dir,
        )

        if not result["success"]:
            return ParseResult.create_failure(result.get("error", "Ошибка файла"), time.time() - start)

        duration = time.time() - start
        warning = ""
        if len(users) < requested:
            warning = f" (запрошено {requested}, доступно {len(users)})"

        parse_result = ParseResult.create_success(
            users=users,
            total_parsed=self._total_parsed,
            unique_users=len(users),
            duplicates_skipped=self._duplicates,
            file_path=result["file_path"],
            duration=duration,
        )
        if warning:
            parse_result.error_message = warning
        return parse_result

    async def _resolve_chat(self, client: Client, chat_link: str) -> Chat:
        link = chat_link.strip()
        for prefix in ("https://t.me/", "http://t.me/", "t.me/"):
            if link.startswith(prefix):
                link = link[len(prefix):]
                break
        link = link.split("?")[0].strip("/")

        try:
            if link.startswith("+") or "joinchat" in chat_link:
                return await client.get_chat(chat_link)
            return await client.get_chat(link)
        except (UsernameInvalid, UsernameNotOccupied, PeerIdInvalid, ChannelPrivate) as e:
            raise ValueError(f"Не удалось открыть чат: {e}") from e

    def _user_to_info(self, user: User, source: str) -> UserInfo:
        return UserInfo(
            user_id=user.id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name,
            is_bot=user.is_bot,
            can_be_added=True,
            parsed_from=source,
            parsed_at=datetime.now(),
        )

    def _add_unique(self, user: UserInfo, users: List[UserInfo]) -> bool:
        self._total_parsed += 1
        if user.user_id in self._seen_ids:
            self._duplicates += 1
            return False
        self._seen_ids.add(user.user_id)
        users.append(user)
        return True

    def _reset_counters(self) -> None:
        self._seen_ids.clear()
        self._duplicates = 0
        self._total_parsed = 0

    async def _check_can_add(self, client: Client, chat: Chat, user_id: int) -> bool:
        """Heuristic: bots/deleted can't be added; privacy-restricted users flagged."""
        try:
            if chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
                try:
                    member = await client.get_chat_member(chat.id, user_id)
                    if member.status in (
                        ChatMemberStatus.MEMBER,
                        ChatMemberStatus.ADMINISTRATOR,
                        ChatMemberStatus.OWNER,
                    ):
                        return True
                except Exception:
                    pass
            user = await client.get_users(user_id)
            if user.is_bot or user.is_deleted:
                return False
            return True
        except Exception:
            return False

    async def _batch_check_addable(
        self,
        client: Client,
        chat: Chat,
        users: List[UserInfo],
        progress: Optional[ProgressCallback],
    ) -> None:
        for i, user in enumerate(users):
            user.can_be_added = await self._check_can_add(client, chat, user.user_id)
            if progress and i % 100 == 0:
                await progress(
                    f"Проверка: {i + 1}/{len(users)}",
                    i + 1,
                    len(users),
                    self._duplicates,
                )
            if i % 20 == 0:
                await asyncio.sleep(0.05)
