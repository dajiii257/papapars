"""
Database migration system for schema updates.
"""

import logging
from typing import List, Tuple
from dataclasses import dataclass
from datetime import datetime

from .connection import DatabaseConnection

logger = logging.getLogger(__name__)


@dataclass
class Migration:
    """Represents a database migration."""
    version: int
    name: str
    sql_up: str
    sql_down: Optional[str] = None
    applied_at: Optional[datetime] = None


class MigrationManager:
    """Manages database schema migrations."""
    
    def __init__(self, connection: DatabaseConnection):
        """
        Initialize migration manager.
        
        Args:
            connection: Database connection
        """
        self.connection = connection
        self.migrations = self._get_migration_definitions()
        
    def _get_migration_definitions(self) -> List[Migration]:
        """
        Define all database migrations.
        
        Returns:
            List of migration definitions
        """
        return [
            Migration(
                version=1,
                name="create_initial_schema",
                sql_up="""
                    CREATE TABLE IF NOT EXISTS migrations (
                        version INTEGER PRIMARY KEY,
                        name TEXT NOT NULL,
                        applied_at TIMESTAMP NOT NULL
                    );
                    
                    CREATE TABLE sessions (
                        id TEXT PRIMARY KEY,
                        encrypted_data TEXT NOT NULL,
                        phone_masked TEXT NOT NULL,
                        created_at TIMESTAMP NOT NULL,
                        last_used TIMESTAMP,
                        invitations_today INTEGER DEFAULT 0,
                        is_active BOOLEAN DEFAULT TRUE,
                        health_score REAL DEFAULT 1.0
                    );
                    
                    CREATE INDEX idx_sessions_active ON sessions (is_active, health_score);
                    CREATE INDEX idx_sessions_invitations ON sessions (invitations_today);
                    
                    CREATE TABLE operations (
                        id TEXT PRIMARY KEY,
                        user_id INTEGER NOT NULL,
                        operation_type TEXT NOT NULL,
                        status TEXT NOT NULL,
                        parameters TEXT NOT NULL,
                        result TEXT,
                        started_at TIMESTAMP NOT NULL,
                        completed_at TIMESTAMP,
                        error_message TEXT
                    );
                    
                    CREATE INDEX idx_operations_user ON operations (user_id);
                    CREATE INDEX idx_operations_status ON operations (status);
                    CREATE INDEX idx_operations_started ON operations (started_at);
                    
                    CREATE TABLE user_states (
                        user_id INTEGER PRIMARY KEY,
                        current_state TEXT NOT NULL,
                        state_data TEXT,
                        last_interaction TIMESTAMP NOT NULL
                    );
                    
                    CREATE INDEX idx_user_states_interaction ON user_states (last_interaction);
                """,
                sql_down="""
                    DROP TABLE IF EXISTS user_states;
                    DROP TABLE IF EXISTS operations;
                    DROP TABLE IF EXISTS sessions;
                    DROP TABLE IF EXISTS migrations;
                """
            ),
            Migration(
                version=2,
                name="add_session_constraints",
                sql_up="""
                    ALTER TABLE sessions ADD COLUMN max_daily_invitations INTEGER DEFAULT 50;
                    ALTER TABLE sessions ADD COLUMN total_invitations INTEGER DEFAULT 0;
                    
                    CREATE INDEX idx_sessions_daily_limit ON sessions (invitations_today, max_daily_invitations);
                """,
                sql_down="""
                    ALTER TABLE sessions DROP COLUMN max_daily_invitations;
                    ALTER TABLE sessions DROP COLUMN total_invitations;
                    DROP INDEX IF EXISTS idx_sessions_daily_limit;
                """
            ),
            Migration(
                version=3,
                name="add_operation_metrics",
                sql_up="""
                    ALTER TABLE operations ADD COLUMN progress REAL DEFAULT 0.0;
                    ALTER TABLE operations ADD COLUMN total_items INTEGER DEFAULT 0;
                    ALTER TABLE operations ADD COLUMN completed_items INTEGER DEFAULT 0;
                    ALTER TABLE operations ADD COLUMN estimated_completion TIMESTAMP;
                    
                    CREATE INDEX idx_operations_progress ON operations (progress, status);
                """,
                sql_down="""
                    ALTER TABLE operations DROP COLUMN progress;
                    ALTER TABLE operations DROP COLUMN total_items;
                    ALTER TABLE operations DROP COLUMN completed_items;
                    ALTER TABLE operations DROP COLUMN estimated_completion;
                    DROP INDEX IF EXISTS idx_operations_progress;
                """
            ),
            Migration(
                version=4,
                name="add_error_logging",
                sql_up="""
                    CREATE TABLE error_logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        error_type TEXT NOT NULL,
                        error_message TEXT NOT NULL,
                        context TEXT,
                        user_id INTEGER,
                        operation_id TEXT,
                        created_at TIMESTAMP NOT NULL,
                        resolved_at TIMESTAMP,
                        FOREIGN KEY (operation_id) REFERENCES operations(id) ON DELETE SET NULL
                    );
                    
                    CREATE INDEX idx_error_logs_type ON error_logs (error_type, created_at);
                    CREATE INDEX idx_error_logs_resolved ON error_logs (resolved_at);
                """,
                sql_down="""
                    DROP TABLE IF EXISTS error_logs;
                    DROP INDEX IF EXISTS idx_error_logs_type;
                    DROP INDEX IF EXISTS idx_error_logs_resolved;
                """
            )
        ]
        
    async def run_migrations(self) -> None:
        """Run all pending migrations."""
        # Create migrations table if it doesn't exist
        await self._ensure_migrations_table()
        
        # Get applied migrations
        applied_versions = await self._get_applied_versions()
        
        # Run pending migrations
        for migration in self.migrations:
            if migration.version not in applied_versions:
                await self._apply_migration(migration)
                
    async def rollback_migration(self, version: int) -> bool:
        """
        Rollback a specific migration.
        
        Args:
            version: Migration version to rollback
            
        Returns:
            True if rollback successful
        """
        migration = next((m for m in self.migrations if m.version == version), None)
        if not migration or not migration.sql_down:
            logger.warning(f"No migration with down SQL found for version {version}")
            return False
            
        try:
            async with self.connection.get_cursor() as cursor:
                # Execute down migration
                await cursor.executescript(migration.sql_down)
                
                # Remove from migrations table
                await cursor.execute(
                    "DELETE FROM migrations WHERE version = ?",
                    (version,)
                )
                
            logger.info(f"Rolled back migration {version}: {migration.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to rollback migration {version}: {e}")
            return False
            
    async def get_current_version(self) -> int:
        """
        Get current database version.
        
        Returns:
            Latest applied migration version
        """
        applied_versions = await self._get_applied_versions()
        return max(applied_versions) if applied_versions else 0
        
    async def get_pending_migrations(self) -> List[Migration]:
        """
        Get list of pending migrations.
        
        Returns:
            List of pending migrations
        """
        applied_versions = await self._get_applied_versions()
        return [m for m in self.migrations if m.version not in applied_versions]
        
    async def _ensure_migrations_table(self) -> None:
        """Ensure migrations table exists."""
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("""
                CREATE TABLE IF NOT EXISTS migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    applied_at TIMESTAMP NOT NULL
                )
            """)
            
    async def _get_applied_versions(self) -> List[int]:
        """Get list of applied migration versions."""
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("SELECT version FROM migrations ORDER BY version")
            rows = await cursor.fetchall()
            return [row[0] for row in rows]
            
    async def _apply_migration(self, migration: Migration) -> None:
        """
        Apply a single migration.
        
        Args:
            migration: Migration to apply
        """
        logger.info(f"Applying migration {migration.version}: {migration.name}")
        
        try:
            async with self.connection.get_cursor() as cursor:
                # Execute migration SQL
                await cursor.executescript(migration.sql_up)
                
                # Record migration
                await cursor.execute("""
                    INSERT INTO migrations (version, name, applied_at)
                    VALUES (?, ?, ?)
                """, (migration.version, migration.name, datetime.now()))
                
            logger.info(f"Successfully applied migration {migration.version}")
            
        except Exception as e:
            logger.error(f"Failed to apply migration {migration.version}: {e}")
            raise
            
    async def create_backup(self, backup_path: str) -> None:
        """
        Create a database backup.
        
        Args:
            backup_path: Path to backup file
        """
        async with self.connection.get_cursor() as cursor:
            await cursor.execute(f"VACUUM INTO '{backup_path}'")
            
    async def restore_backup(self, backup_path: str) -> None:
        """
        Restore database from backup.
        
        Args:
            backup_path: Path to backup file
        """
        # Close existing connection
        await self.connection.close()
        
        # Replace database file with backup
        import shutil
        import os
        
        # Backup current database
        db_path = self.connection.db_path
        if os.path.exists(db_path):
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            old_backup = f"{db_path}.backup_{timestamp}"
            shutil.copy2(db_path, old_backup)
            
        # Copy backup to database location
        shutil.copy2(backup_path, db_path)
        
        # Reconnect
        await self.connection.connect()