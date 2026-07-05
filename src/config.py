"""Application configuration loaded from environment variables or config_local.py."""

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Попытка загрузить config_local.py если он существует
config_local_path = BASE_DIR / "config_local.py"
if config_local_path.exists():
    try:
        # Добавляем BASE_DIR в sys.path для импорта
        if str(BASE_DIR) not in sys.path:
            sys.path.insert(0, str(BASE_DIR))
        
        # Импортируем config_local как модуль
        import config_local
        
        # Устанавливаем переменные окружения из config_local.py
        os.environ["BOT_TOKEN"] = getattr(config_local, "BOT_TOKEN", "")
        os.environ["API_ID"] = str(getattr(config_local, "API_ID", "0"))
        os.environ["API_HASH"] = getattr(config_local, "API_HASH", "")
        
        if hasattr(config_local, "ENCRYPTION_KEY"):
            os.environ["ENCRYPTION_KEY"] = config_local.ENCRYPTION_KEY
        if hasattr(config_local, "DB_PATH"):
            os.environ["DB_PATH"] = config_local.DB_PATH
        if hasattr(config_local, "OUTPUT_DIR"):
            os.environ["OUTPUT_DIR"] = config_local.OUTPUT_DIR
        if hasattr(config_local, "SESSIONS_DIR"):
            os.environ["SESSIONS_DIR"] = config_local.SESSIONS_DIR
        if hasattr(config_local, "DAILY_INVITE_LIMIT"):
            os.environ["DAILY_INVITE_LIMIT"] = str(config_local.DAILY_INVITE_LIMIT)
        if hasattr(config_local, "INVITE_DELAY"):
            os.environ["INVITE_DELAY"] = str(config_local.INVITE_DELAY)
        if hasattr(config_local, "PARSE_BATCH_DELAY"):
            os.environ["PARSE_BATCH_DELAY"] = str(config_local.PARSE_BATCH_DELAY)
            
        print(f"✅ Конфигурация загружена из config_local.py")
    except Exception as e:
        print(f"⚠️ Ошибка загрузки config_local.py: {e}, используем .env")
        load_dotenv()
else:
    load_dotenv()


@dataclass
class Config:
    bot_token: str
    api_id: int
    api_hash: str
    db_path: str
    encryption_key: str
    output_dir: str
    sessions_dir: str
    daily_invite_limit: int = 50
    invite_delay: float = 2.0
    parse_batch_delay: float = 0.3

    @classmethod
    def from_env(cls) -> "Config":
        bot_token = os.environ.get("BOT_TOKEN", "")
        api_id = int(os.environ.get("API_ID", "0"))
        api_hash = os.environ.get("API_HASH", "")
        encryption_key = os.environ.get("ENCRYPTION_KEY", "")

        if not bot_token:
            raise ValueError("BOT_TOKEN не задан в .env")
        if not api_id or not api_hash:
            raise ValueError("API_ID и API_HASH обязательны (my.telegram.org)")

        output_dir = os.environ.get("OUTPUT_DIR", str(BASE_DIR / "output"))
        sessions_dir = os.environ.get("SESSIONS_DIR", str(BASE_DIR / "sessions"))

        Path(output_dir).mkdir(parents=True, exist_ok=True)
        Path(sessions_dir).mkdir(parents=True, exist_ok=True)

        return cls(
            bot_token=bot_token,
            api_id=api_id,
            api_hash=api_hash,
            db_path=os.environ.get("DB_PATH", str(BASE_DIR / "telegram_bot.db")),
            encryption_key=encryption_key or "",
            output_dir=output_dir,
            sessions_dir=sessions_dir,
            daily_invite_limit=int(os.environ.get("DAILY_INVITE_LIMIT", "50")),
            invite_delay=float(os.environ.get("INVITE_DELAY", "2.0")),
            parse_batch_delay=float(os.environ.get("PARSE_BATCH_DELAY", "0.3")),
        )
