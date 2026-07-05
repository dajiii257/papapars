"""
Example usage of the database component.
"""

import asyncio
import json
from datetime import datetime

from .database import Database
from .config import DatabaseConfig


async def example_session_management():
    """Example: Session management workflow."""
    print("=== Session Management Example ===")
    
    # Initialize database
    db = Database()
    
    async with db:
        # Create a new encrypted session
        session_data = {
            "telegram_session": "encrypted_session_data_here",
            "api_id": 12345,
            "api_hash": "abcdef1234567890",
            "device_model": "Example Device",
            "system_version": "Windows 10"
        }
        
        session_id = await db.create_session(
            session_data=session_data,
            phone_number="+79001234567"
        )
        
        print(f"Created session: {session_id}")
        
        # Retrieve session
        retrieved_data = await db.get_session(session_id)
        print(f"Retrieved session data: {json.dumps(retrieved_data, indent=2)}")
        
        # Get available sessions
        available_sessions = await db.get_available_sessions()
        print(f"Available sessions: {len(available_sessions)}")
        
        for session in available_sessions:
            print(f"  - {session.phone_masked}: {session.invitations_today}/50, health: {session.health_score:.2f}")
        
        # Mark session as used
        await db.mark_session_used(session_id, invitations=5)
        print("Marked session as used (5 invitations)")
        
        # Update session health
        await db.update_session_health(session_id, success=True)
        print("Updated session health (success)")


async def example_operation_tracking():
    """Example: Operation tracking workflow."""
    print("\n=== Operation Tracking Example ===")
    
    db = Database()
    
    async with db:
        # Create a parse operation
        operation_params = {
            "chat_link": "https://t.me/test_chat",
            "quantity": 500,
            "method": "members"
        }
        
        operation_id = await db.create_operation(
            user_id=123456789,
            operation_type="parse",
            parameters=operation_params
        )
        
        print(f"Created operation: {operation_id}")
        
        # Update operation status
        await db.update_operation_status(
            operation_id=operation_id,
            status="running"
        )
        print("Updated operation status to 'running'")
        
        # Update with result
        result = {
            "users_parsed": 450,
            "unique_users": 445,
            "duplicates_skipped": 5,
            "file_path": "/path/to/output.txt",
            "duration_seconds": 25.5
        }
        
        await db.update_operation_status(
            operation_id=operation_id,
            status="completed",
            result=result
        )
        print("Updated operation status to 'completed' with result")
        
        # Get user operations
        user_operations = await db.get_user_operations(user_id=123456789, limit=5)
        print(f"User operations: {len(user_operations)}")
        
        for op in user_operations:
            duration = op.duration
            print(f"  - {op.operation_type}: {op.status}, duration: {duration:.1f}s")


async def example_user_state_management():
    """Example: User state management workflow."""
    print("\n=== User State Management Example ===")
    
    db = Database()
    
    async with db:
        # Set user state
        user_id = 987654321
        state_data = {
            "current_menu": "main",
            "selected_chat": "https://t.me/example",
            "parsing_method": "members",
            "quantity": 1000
        }
        
        await db.set_user_state(
            user_id=user_id,
            current_state="parsing_configuration",
            state_data=state_data
        )
        
        print(f"Set user {user_id} state to 'parsing_configuration'")
        
        # Get user state
        user_state = await db.get_user_state(user_id)
        if user_state:
            print(f"Current state: {user_state.current_state}")
            print(f"State data: {user_state.get_state_data()}")
            print(f"Last interaction: {user_state.last_interaction}")
        
        # Clear user state
        await db.clear_user_state(user_id)
        print(f"Cleared user {user_id} state")


async def example_migration_system():
    """Example: Migration system."""
    print("\n=== Migration System Example ===")
    
    db = Database()
    
    async with db:
        # Database is automatically migrated on initialization
        print("Database initialized and migrated")
        
        # Get current version
        current_version = await db.migrations.get_current_version()
        print(f"Current database version: {current_version}")
        
        # Get pending migrations (should be empty after initialization)
        pending = await db.migrations.get_pending_migrations()
        print(f"Pending migrations: {len(pending)}")


async def main():
    """Run all examples."""
    print("Database Component Examples")
    print("=" * 40)
    
    await example_session_management()
    await example_operation_tracking()
    await example_user_state_management()
    await example_migration_system()
    
    print("\n" + "=" * 40)
    print("All examples completed successfully!")


if __name__ == "__main__":
    asyncio.run(main())