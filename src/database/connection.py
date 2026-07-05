"""
Database connection management for SQLite with aiosqlite.
"""

import asyncio
import aiosqlite
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional


class DatabaseConnection:
    """Manages SQLite database connections with connection pooling."""
    
    def __init__(self, db_path: str = "telegram_bot.db"):
        """
        Initialize database connection manager.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self._connection: Optional[aiosqlite.Connection] = None
        
    async def connect(self) -> None:
        """Establish database connection."""
        if self._connection is None:
            self._connection = await aiosqlite.connect(self.db_path)
            # Enable foreign keys
            await self._connection.execute("PRAGMA foreign_keys = ON")
            # Return rows as dictionaries
            self._connection.row_factory = aiosqlite.Row
            # Enable Write-Ahead Logging for better concurrency
            await self._connection.execute("PRAGMA journal_mode = WAL")
            # Set busy timeout to handle concurrent writes gracefully
            await self._connection.execute("PRAGMA busy_timeout = 5000")
            
    async def close(self) -> None:
        """Close database connection."""
        if self._connection:
            await self._connection.close()
            self._connection = None
            
    @asynccontextmanager
    async def get_cursor(self) -> AsyncGenerator[aiosqlite.Cursor, None]:
        """
        Get a database cursor with automatic transaction management.
        
        Yields:
            Database cursor
        """
        if self._connection is None:
            await self.connect()
            
        async with self._connection.cursor() as cursor:
            try:
                yield cursor
                await self._connection.commit()
            except Exception:
                await self._connection.rollback()
                raise
                
    async def execute(self, query: str, params: tuple = ()) -> None:
        """
        Execute a SQL query.
        
        Args:
            query: SQL query string
            params: Query parameters
        """
        async with self.get_cursor() as cursor:
            await cursor.execute(query, params)
            
    async def fetchone(self, query: str, params: tuple = ()) -> Optional[aiosqlite.Row]:
        """
        Fetch a single row from the database.
        
        Args:
            query: SQL query string
            params: Query parameters
            
        Returns:
            Row data or None
        """
        async with self.get_cursor() as cursor:
            await cursor.execute(query, params)
            return await cursor.fetchone()
            
    async def fetchall(self, query: str, params: tuple = ()) -> list:
        """
        Fetch all rows from the database.
        
        Args:
            query: SQL query string
            params: Query parameters
            
        Returns:
            List of rows
        """
        async with self.get_cursor() as cursor:
            await cursor.execute(query, params)
            return await cursor.fetchall()
            
    async def table_exists(self, table_name: str) -> bool:
        """
        Check if a table exists in the database.
        
        Args:
            table_name: Table name to check
            
        Returns:
            True if table exists
        """
        query = """
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name=?
        """
        result = await self.fetchone(query, (table_name,))
        return result is not None
        
    async def get_table_info(self, table_name: str) -> list:
        """
        Get column information for a table.
        
        Args:
            table_name: Table name
            
        Returns:
            List of column information
        """
        query = f"PRAGMA table_info({table_name})"
        return await self.fetchall(query)