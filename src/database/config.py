"""
Database configuration settings.
"""

import os
from typing import Optional


class DatabaseConfig:
    """Database configuration."""
    
    def __init__(self):
        # Database file path
        self.db_path = os.environ.get("DB_PATH", "telegram_bot.db")
        
        # Encryption key (should be set as environment variable in production)
        self.encryption_key = os.environ.get("ENCRYPTION_KEY")
        
        # Connection settings
        self.connection_timeout = float(os.environ.get("DB_CONNECTION_TIMEOUT", "30.0"))
        self.max_connections = int(os.environ.get("DB_MAX_CONNECTIONS", "10"))
        
        # Migration settings
        self.auto_migrate = os.environ.get("DB_AUTO_MIGRATE", "true").lower() == "true"
        self.backup_before_migrate = os.environ.get("DB_BACKUP_BEFORE_MIGRATE", "true").lower() == "true"
        self.backup_path = os.environ.get("DB_BACKUP_PATH", "backups")
        
        # Performance settings
        self.enable_wal = os.environ.get("DB_ENABLE_WAL", "true").lower() == "true"
        self.cache_size = int(os.environ.get("DB_CACHE_SIZE", "-2000"))  # 2MB in pages
        
        # Cleanup settings
        self.cleanup_old_states_hours = int(os.environ.get("CLEANUP_STATES_HOURS", "24"))
        self.cleanup_old_operations_days = int(os.environ.get("CLEANUP_OPERATIONS_DAYS", "30"))
        self.cleanup_old_errors_days = int(os.environ.get("CLEANUP_ERRORS_DAYS", "7"))
        
    def validate(self) -> bool:
        """Validate configuration."""
        if not self.db_path:
            raise ValueError("Database path cannot be empty")
            
        if not os.path.isabs(self.db_path):
            # Ensure directory exists
            db_dir = os.path.dirname(self.db_path)
            if db_dir and not os.path.exists(db_dir):
                os.makedirs(db_dir, exist_ok=True)
                
        return True
    
    def get_connection_string(self) -> str:
        """Get database connection string."""
        return f"sqlite:///{self.db_path}"
    
    @staticmethod
    def generate_encryption_key() -> str:
        """Generate a new encryption key."""
        from .encryption import AESEncryption
        return AESEncryption.generate_new_key()
    
    @classmethod
    def from_env(cls) -> 'DatabaseConfig':
        """Create configuration from environment variables."""
        config = cls()
        config.validate()
        return config