"""
Utility functions for database operations.
"""

import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from dataclasses import asdict

from .database import Database
from .models import SessionModel, OperationModel, UserStateModel


async def export_database_stats(db: Database) -> Dict[str, Any]:
    """
    Export database statistics.
    
    Args:
        db: Database instance
        
    Returns:
        Dictionary with statistics
    """
    stats = {}
    
    async with db.connection.get_cursor() as cursor:
        # Session statistics
        await cursor.execute("""
            SELECT 
                COUNT(*) as total_sessions,
                SUM(CASE WHEN is_active = TRUE THEN 1 ELSE 0 END) as active_sessions,
                AVG(health_score) as avg_health_score,
                SUM(invitations_today) as total_invitations_today,
                SUM(total_invitations) as total_invitations_all_time
            FROM sessions
        """)
        session_stats = await cursor.fetchone()
        stats['sessions'] = dict(session_stats)
        
        # Operation statistics
        await cursor.execute("""
            SELECT 
                COUNT(*) as total_operations,
                SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as completed_operations,
                SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed_operations,
                AVG(CASE WHEN completed_at IS NOT NULL THEN 
                    (julianday(completed_at) - julianday(started_at)) * 86400 
                END) as avg_duration_seconds
            FROM operations
            WHERE started_at > datetime('now', '-30 days')
        """)
        operation_stats = await cursor.fetchone()
        stats['operations'] = dict(operation_stats)
        
        # User state statistics
        await cursor.execute("""
            SELECT 
                COUNT(*) as total_users,
                COUNT(DISTINCT current_state) as unique_states
            FROM user_states
        """)
        user_stats = await cursor.fetchone()
        stats['users'] = dict(user_stats)
        
    return stats


async def cleanup_old_data(db: Database, days_to_keep: int = 30) -> Dict[str, int]:
    """
    Clean up old data from database.
    
    Args:
        db: Database instance
        days_to_keep: Number of days to keep data
        
    Returns:
        Dictionary with cleanup counts
    """
    cleanup_counts = {}
    cutoff_date = datetime.now() - timedelta(days=days_to_keep)
    
    async with db.connection.get_cursor() as cursor:
        # Clean up old operations
        await cursor.execute("""
            DELETE FROM operations 
            WHERE started_at < ?
        """, (cutoff_date,))
        cleanup_counts['operations'] = cursor.rowcount
        
        # Clean up old user states (keep only active ones)
        await cursor.execute("""
            DELETE FROM user_states 
            WHERE last_interaction < datetime('now', '-7 days')
        """)
        cleanup_counts['user_states'] = cursor.rowcount
        
        # Clean up resolved errors
        await cursor.execute("""
            DELETE FROM error_logs 
            WHERE resolved_at IS NOT NULL 
            AND resolved_at < ?
        """, (cutoff_date,))
        cleanup_counts['error_logs'] = cursor.rowcount
        
    return cleanup_counts


async def export_data_to_json(db: Database, export_path: str) -> None:
    """
    Export database data to JSON file.
    
    Args:
        db: Database instance
        export_path: Path to export file
    """
    export_data = {}
    
    async with db.connection.get_cursor() as cursor:
        # Export sessions
        await cursor.execute("SELECT * FROM sessions")
        sessions = await cursor.fetchall()
        export_data['sessions'] = [dict(session) for session in sessions]
        
        # Export recent operations
        await cursor.execute("""
            SELECT * FROM operations 
            WHERE started_at > datetime('now', '-7 days')
            ORDER BY started_at DESC
        """)
        operations = await cursor.fetchall()
        export_data['operations'] = [dict(op) for op in operations]
        
        # Export active user states
        await cursor.execute("""
            SELECT * FROM user_states 
            WHERE last_interaction > datetime('now', '-1 day')
        """)
        user_states = await cursor.fetchall()
        export_data['user_states'] = [dict(state) for state in user_states]
        
        # Export recent errors
        await cursor.execute("""
            SELECT * FROM error_logs 
            WHERE created_at > datetime('now', '-7 days')
            ORDER BY created_at DESC
        """)
        errors = await cursor.fetchall()
        export_data['error_logs'] = [dict(error) for error in errors]
    
    # Write to JSON file
    with open(export_path, 'w', encoding='utf-8') as f:
        json.dump(export_data, f, indent=2, default=str)


async def check_database_health(db: Database) -> Dict[str, Any]:
    """
    Check database health and integrity.
    
    Args:
        db: Database instance
        
    Returns:
        Health status dictionary
    """
    health_status = {
        'database_file_exists': False,
        'tables_exist': {},
        'row_counts': {},
        'integrity_check': 'unknown',
        'last_backup': None
    }
    
    import os
    db_path = db.connection.db_path
    
    # Check database file
    health_status['database_file_exists'] = os.path.exists(db_path)
    
    if health_status['database_file_exists']:
        health_status['file_size_mb'] = os.path.getsize(db_path) / (1024 * 1024)
    
    # Check table existence and row counts
    tables_to_check = ['sessions', 'operations', 'user_states', 'error_logs', 'migrations']
    
    for table in tables_to_check:
        exists = await db.connection.table_exists(table)
        health_status['tables_exist'][table] = exists
        
        if exists:
            await db.connection.cursor.execute(f"SELECT COUNT(*) FROM {table}")
            row = await db.connection.cursor.fetchone()
            health_status['row_counts'][table] = row[0] if row else 0
    
    # Run integrity check
    try:
        await db.connection.execute("PRAGMA integrity_check")
        integrity_result = await db.connection.fetchone("PRAGMA integrity_check")
        health_status['integrity_check'] = integrity_result[0] if integrity_result else 'unknown'
    except Exception as e:
        health_status['integrity_check'] = f"error: {str(e)}"
    
    # Check for recent backups
    backup_dir = "backups"
    if os.path.exists(backup_dir):
        backup_files = [f for f in os.listdir(backup_dir) if f.endswith('.db')]
        if backup_files:
            latest_backup = max(backup_files, key=lambda f: os.path.getmtime(os.path.join(backup_dir, f)))
            health_status['last_backup'] = {
                'file': latest_backup,
                'age_days': (datetime.now() - datetime.fromtimestamp(
                    os.path.getmtime(os.path.join(backup_dir, latest_backup))
                )).days
            }
    
    return health_status


async def reset_daily_limits(db: Database) -> Dict[str, Any]:
    """
    Reset daily invitation limits for all sessions.
    
    Args:
        db: Database instance
        
    Returns:
        Reset statistics
    """
    reset_stats = {}
    
    async with db.connection.get_cursor() as cursor:
        # Get stats before reset
        await cursor.execute("""
            SELECT 
                COUNT(*) as total_sessions,
                SUM(invitations_today) as total_invitations,
                AVG(health_score) as avg_health_score
            FROM sessions
        """)
        before_stats = await cursor.fetchone()
        reset_stats['before'] = dict(before_stats)
        
        # Reset daily counts
        await cursor.execute("""
            UPDATE sessions 
            SET invitations_today = 0, 
                is_active = TRUE
        """)
        reset_stats['sessions_updated'] = cursor.rowcount
        
        # Get stats after reset
        await cursor.execute("""
            SELECT 
                COUNT(*) as total_sessions,
                SUM(invitations_today) as total_invitations,
                AVG(health_score) as avg_health_score
            FROM sessions
        """)
        after_stats = await cursor.fetchone()
        reset_stats['after'] = dict(after_stats)
    
    return reset_stats


async def find_inactive_sessions(db: Database, days_inactive: int = 7) -> List[SessionModel]:
    """
    Find sessions that have been inactive for specified days.
    
    Args:
        db: Database instance
        days_inactive: Number of days to consider as inactive
        
    Returns:
        List of inactive sessions
    """
    cutoff_date = datetime.now() - timedelta(days=days_inactive)
    
    async with db.connection.get_cursor() as cursor:
        await cursor.execute("""
            SELECT * FROM sessions 
            WHERE last_used < ? 
            AND is_active = TRUE
            ORDER BY last_used ASC
        """, (cutoff_date,))
        
        rows = await cursor.fetchall()
        return [SessionModel.from_row(row) for row in rows]


async def find_failed_operations(db: Database, days_back: int = 7) -> List[OperationModel]:
    """
    Find failed operations within specified time range.
    
    Args:
        db: Database instance
        days_back: Number of days to look back
        
    Returns:
        List of failed operations
    """
    cutoff_date = datetime.now() - timedelta(days=days_back)
    
    async with db.connection.get_cursor() as cursor:
        await cursor.execute("""
            SELECT * FROM operations 
            WHERE status = 'failed' 
            AND started_at > ?
            ORDER BY started_at DESC
        """, (cutoff_date,))
        
        rows = await cursor.fetchall()
        return [OperationModel.from_row(row) for row in rows]