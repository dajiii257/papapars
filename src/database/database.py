"""
Main database class for Telegram Parser-Inviter Bot.
Handles connection management, encrypted storage, and CRUD operations.
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import asdict

import aiosqlite
from cryptography.fernet import Fernet

from .connection import DatabaseConnection
from .encryption import AESEncryption
from .migrations import MigrationManager
from .models import SessionModel, OperationModel, UserStateModel


class Database:
    """Main database interface for the Telegram bot."""
    
    def __init__(self, db_path: str = "telegram_bot.db", encryption_key: Optional[str] = None):
        """
        Initialize database connection.
        
        Args:
            db_path: Path to SQLite database file
            encryption_key: Encryption key for sensitive data (generated if None)
        """
        self.db_path = db_path
        self.connection = DatabaseConnection(db_path)
        self.encryption = AESEncryption(encryption_key)
        self.migrations = MigrationManager(self.connection)
        
    async def initialize(self) -> None:
        """Initialize database connection and run migrations."""
        await self.connection.connect()
        await self.migrations.run_migrations()
        
    async def close(self) -> None:
        """Close database connection."""
        await self.connection.close()
        
    async def __aenter__(self):
        """Async context manager entry."""
        await self.initialize()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()
    
    # Session operations
    async def create_session(self, session_data: Dict[str, Any], phone_number: str) -> str:
        """
        Create a new encrypted session.
        
        Args:
            session_data: Telegram session data to encrypt
            phone_number: User's phone number (will be masked)
            
        Returns:
            Session ID
        """
        session_id = self._generate_session_id(phone_number)
        phone_masked = self._mask_phone_number(phone_number)
        
        # Encrypt session data
        encrypted_data = await self.encryption.encrypt(json.dumps(session_data))
        
        now = datetime.now()
        session = SessionModel(
            id=session_id,
            encrypted_data=encrypted_data,
            phone_masked=phone_masked,
            created_at=now,
            last_used=now,
            invitations_today=0,
            is_active=True,
            health_score=1.0
        )
        
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("""
                INSERT INTO sessions (id, encrypted_data, phone_masked, created_at, last_used, 
                                     invitations_today, is_active, health_score)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, asdict(session).values())
            
        return session_id
    
    async def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve and decrypt session data.
        
        Args:
            session_id: Session ID
            
        Returns:
            Decrypted session data or None if not found
        """
        async with self.connection.get_cursor() as cursor:
            await cursor.execute(
                "SELECT * FROM sessions WHERE id = ?",
                (session_id,)
            )
            row = await cursor.fetchone()
            
        if not row:
            return None
            
        session = SessionModel.from_row(row)
        
        # Update last used timestamp
        await self._update_session_last_used(session_id)
        
        # Decrypt session data
        decrypted_data = await self.encryption.decrypt(session.encrypted_data)
        return json.loads(decrypted_data)
    
    async def get_available_sessions(self, min_health_score: float = 0.5) -> List[SessionModel]:
        """
        Get available active sessions with good health.
        
        Args:
            min_health_score: Minimum health score for session to be considered available
            
        Returns:
            List of available sessions
        """
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("""
                SELECT * FROM sessions 
                WHERE is_active = TRUE 
                AND health_score >= ?
                AND invitations_today < 50
                ORDER BY health_score DESC, invitations_today ASC
            """, (min_health_score,))
            
            rows = await cursor.fetchall()
            return [SessionModel.from_row(row) for row in rows]
    
    async def mark_session_used(self, session_id: str, invitations: int = 1) -> None:
        """
        Update session usage statistics.
        
        Args:
            session_id: Session ID
            invitations: Number of invitations made
        """
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("""
                UPDATE sessions 
                SET invitations_today = invitations_today + ?, 
                    last_used = ?
                WHERE id = ?
            """, (invitations, datetime.now(), session_id))
    
    async def reset_daily_counts(self) -> None:
        """Reset daily invitation counts for all sessions."""
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("""
                UPDATE sessions 
                SET invitations_today = 0, 
                    is_active = TRUE
                WHERE is_active = FALSE
            """)
    
    async def update_session_health(self, session_id: str, success: bool) -> None:
        """
        Update session health score based on operation success.
        
        Args:
            session_id: Session ID
            success: Whether the operation succeeded
        """
        adjustment = 0.05 if success else -0.1
        
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("""
                UPDATE sessions 
                SET health_score = MAX(0.0, MIN(1.0, health_score + ?))
                WHERE id = ?
            """, (adjustment, session_id))
    
    # Operation operations
    async def create_operation(self, user_id: int, operation_type: str, 
                               parameters: Dict[str, Any]) -> str:
        """
        Create a new operation record.
        
        Args:
            user_id: Telegram user ID
            operation_type: 'parse' or 'invite'
            parameters: Operation parameters
            
        Returns:
            Operation ID
        """
        operation_id = self._generate_operation_id()
        
        operation = OperationModel(
            id=operation_id,
            user_id=user_id,
            operation_type=operation_type,
            status='pending',
            parameters=json.dumps(parameters),
            result=None,
            started_at=datetime.now(),
            completed_at=None,
            error_message=None
        )
        
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("""
                INSERT INTO operations (id, user_id, operation_type, status, parameters, 
                                      result, started_at, completed_at, error_message)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, asdict(operation).values())
            
        return operation_id
    
    async def update_operation_status(self, operation_id: str, status: str, 
                                      result: Optional[Dict[str, Any]] = None,
                                      error_message: Optional[str] = None) -> None:
        """
        Update operation status and result.
        
        Args:
            operation_id: Operation ID
            status: New status ('running', 'completed', 'failed')
            result: Operation result data
            error_message: Error message if failed
        """
        completed_at = datetime.now() if status in ['completed', 'failed'] else None
        
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("""
                UPDATE operations 
                SET status = ?, 
                    result = ?, 
                    completed_at = ?, 
                    error_message = ?
                WHERE id = ?
            """, (status, json.dumps(result) if result else None, 
                  completed_at, error_message, operation_id))
    
    async def get_user_operations(self, user_id: int, limit: int = 10) -> List[OperationModel]:
        """
        Get recent operations for a user.
        
        Args:
            user_id: Telegram user ID
            limit: Maximum number of operations to return
            
        Returns:
            List of operations
        """
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("""
                SELECT * FROM operations 
                WHERE user_id = ? 
                ORDER BY started_at DESC 
                LIMIT ?
            """, (user_id, limit))
            
            rows = await cursor.fetchall()
            return [OperationModel.from_row(row) for row in rows]
    
    # User state operations
    async def get_user_state(self, user_id: int) -> Optional[UserStateModel]:
        """
        Get current state for a user.
        
        Args:
            user_id: Telegram user ID
            
        Returns:
            User state or None if not found
        """
        async with self.connection.get_cursor() as cursor:
            await cursor.execute(
                "SELECT * FROM user_states WHERE user_id = ?",
                (user_id,)
            )
            row = await cursor.fetchone()
            
        if not row:
            return None
            
        return UserStateModel.from_row(row)
    
    async def set_user_state(self, user_id: int, current_state: str, 
                             state_data: Optional[Dict[str, Any]] = None) -> None:
        """
        Set or update user state.
        
        Args:
            user_id: Telegram user ID
            current_state: Current state identifier
            state_data: Optional state data
        """
        now = datetime.now()
        state_data_json = json.dumps(state_data) if state_data else None
        
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("""
                INSERT OR REPLACE INTO user_states (user_id, current_state, state_data, last_interaction)
                VALUES (?, ?, ?, ?)
            """, (user_id, current_state, state_data_json, now))
    
    async def clear_user_state(self, user_id: int) -> None:
        """
        Clear user state.
        
        Args:
            user_id: Telegram user ID
        """
        async with self.connection.get_cursor() as cursor:
            await cursor.execute(
                "DELETE FROM user_states WHERE user_id = ?",
                (user_id,)
            )
    
    async def cleanup_old_states(self, max_age_hours: int = 24) -> None:
        """
        Clean up old user states.
        
        Args:
            max_age_hours: Maximum age in hours
        """
        cutoff_time = datetime.now().timestamp() - (max_age_hours * 3600)
        
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("""
                DELETE FROM user_states 
                WHERE last_interaction < ?
            """, (cutoff_time,))
    
    async def get_all_sessions(self) -> List[SessionModel]:
        """Get all stored sessions."""
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("SELECT * FROM sessions ORDER BY created_at DESC")
            rows = await cursor.fetchall()
            return [SessionModel.from_row(row) for row in rows]

    async def delete_session(self, session_id: str) -> bool:
        """Delete a session by ID."""
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            return cursor.rowcount > 0

    async def get_session_model(self, session_id: str) -> Optional[SessionModel]:
        """Get session model without decrypting data."""
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("SELECT * FROM sessions WHERE id = ?", (session_id,))
            row = await cursor.fetchone()
        if not row:
            return None
        return SessionModel.from_row(row)

    async def update_session_string(self, session_id: str, session_data: Dict[str, Any]) -> None:
        """Update encrypted session data."""
        encrypted_data = await self.encryption.encrypt(json.dumps(session_data))
        async with self.connection.get_cursor() as cursor:
            await cursor.execute(
                "UPDATE sessions SET encrypted_data = ? WHERE id = ?",
                (encrypted_data, session_id),
            )

    # Helper methods
    def _generate_session_id(self, phone_number: str) -> str:
        """Generate unique session ID from phone number and timestamp."""
        timestamp = int(datetime.now().timestamp())
        phone_hash = hash(phone_number) % 10000
        return f"session_{phone_hash}_{timestamp}"
    
    def _generate_operation_id(self) -> str:
        """Generate unique operation ID."""
        timestamp = int(datetime.now().timestamp() * 1000)
        random_suffix = hash(str(timestamp)) % 10000
        return f"op_{timestamp}_{random_suffix}"
    
    def _mask_phone_number(self, phone_number: str) -> str:
        """Mask phone number for display."""
        if len(phone_number) < 7:
            return phone_number
        return phone_number[:4] + "*" * (len(phone_number) - 7) + phone_number[-3:]
    
    async def _update_session_last_used(self, session_id: str) -> None:
        """Update session last used timestamp."""
        async with self.connection.get_cursor() as cursor:
            await cursor.execute("""
                UPDATE sessions 
                SET last_used = ?
                WHERE id = ?
            """, (datetime.now(), session_id))