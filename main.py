#!/usr/bin/env python3
"""Telegram Parser + Inviter Bot — entry point."""

import asyncio
import logging
import signal
import sys
from pathlib import Path

# Ensure project root is on path
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from src.bot.handlers import create_dispatcher, setup_services
from src.config import Config
from src.database.database import Database
from src.file_handler.handler import FileHandler
from src.inviter.inviter import Inviter
from src.parser.parser import Parser
from src.session_manager.manager import SessionManager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main() -> None:
    config = Config.from_env()
    db = Database(config.db_path, config.encryption_key or None)
    await db.initialize()

    sessions = SessionManager(config, db)
    files = FileHandler(temp_dir=config.output_dir)
    parser = Parser(config, sessions, files)
    inviter = Inviter(config, sessions, files)

    setup_services(config, db, sessions, parser, inviter)

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN),
    )
    dp = create_dispatcher()

    logger.info("Bot starting...")
    try:
        await dp.start_polling(bot)
    finally:
        await sessions.disconnect_all()
        await db.close()
        await bot.session.close()
        logger.info("Bot stopped.")


def run() -> None:
    if sys.platform != "win32":
        loop = asyncio.new_event_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(asyncio.sleep(0)))
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Interrupted.")


if __name__ == "__main__":
    run()
