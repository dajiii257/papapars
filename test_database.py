"""
Test the database component implementation.
"""

import asyncio
import tempfile
import os
from src.database import Database


async def test_database_creation():
    """Test basic database creation and initialization."""
    print("Testing database creation...")
    
    # Use temporary database for testing
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp:
        db_path = tmp.name
    
    try:
        # Create database instance
        db = Database(db_path=db_path)
        
        # Initialize database (creates tables)
        await db.initialize()
        
        # Test basic operations
        print("✓ Database initialized successfully")
        
        # Test session creation
        session_data = {
            "test": "session_data",
            "api_id": 12345,
            "api_hash": "test_hash"
        }
        
        session_id = await db.create_session(
            session_data=session_data,
            phone_number="+79001234567"
        )
        
        print(f"✓ Created session: {session_id}")
        
        # Test session retrieval
        retrieved = await db.get_session(session_id)
        assert retrieved is not None
        assert retrieved["test"] == "session_data"
        print("✓ Session retrieved and decrypted successfully")
        
        # Test available sessions
        sessions = await db.get_available_sessions()
        assert len(sessions) == 1
        print(f"✓ Found {len(sessions)} available sessions")
        
        # Test operation creation
        operation_params = {
            "chat_link": "https://t.me/test",
            "quantity": 100
        }
        
        operation_id = await db.create_operation(
            user_id=123456789,
            operation_type="parse",
            parameters=operation_params
        )
        
        print(f"✓ Created operation: {operation_id}")
        
        # Test operation status update
        await db.update_operation_status(
            operation_id=operation_id,
            status="completed",
            result={"users_parsed": 95}
        )
        
        print("✓ Operation status updated successfully")
        
        # Test user operations retrieval
        operations = await db.get_user_operations(user_id=123456789)
        assert len(operations) == 1
        print(f"✓ Retrieved {len(operations)} user operations")
        
        # Test user state management
        await db.set_user_state(
            user_id=123456789,
            current_state="testing",
            state_data={"test": "data"}
        )
        
        user_state = await db.get_user_state(123456789)
        assert user_state is not None
        assert user_state.current_state == "testing"
        print("✓ User state managed successfully")
        
        # Test cleanup
        await db.clear_user_state(123456789)
        user_state = await db.get_user_state(123456789)
        assert user_state is None
        print("✓ User state cleared successfully")
        
        # Test session usage tracking
        await db.mark_session_used(session_id, invitations=10)
        print("✓ Session usage tracked successfully")
        
        # Test session health update
        await db.update_session_health(session_id, success=True)
        print("✓ Session health updated successfully")
        
        # Test daily count reset
        await db.reset_daily_counts()
        print("✓ Daily counts reset successfully")
        
        # Close database
        await db.close()
        print("✓ Database closed successfully")
        
        print("\n✅ All database tests passed!")
        
    finally:
        # Clean up temporary file
        if os.path.exists(db_path):
            os.unlink(db_path)


async def test_encryption():
    """Test encryption/decryption functionality."""
    print("\nTesting encryption...")
    
    from src.database.encryption import AESEncryption
    
    # Create encryption instance
    encryption = AESEncryption()
    
    # Test encryption/decryption
    test_data = "This is a secret message"
    encrypted = await encryption.encrypt(test_data)
    decrypted = await encryption.decrypt(encrypted)
    
    assert decrypted == test_data
    print("✓ Encryption/decryption works correctly")
    
    # Test key generation
    key = encryption.get_key_base64()
    assert len(key) > 0
    print("✓ Key generation works correctly")
    
    print("✅ Encryption tests passed!")


async def test_migrations():
    """Test migration system."""
    print("\nTesting migrations...")
    
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp:
        db_path = tmp.name
    
    try:
        from src.database.connection import DatabaseConnection
        from src.database.migrations import MigrationManager
        
        # Create connection and migration manager
        connection = DatabaseConnection(db_path)
        await connection.connect()
        migrations = MigrationManager(connection)
        
        # Run migrations
        await migrations.run_migrations()
        
        # Check current version
        version = await migrations.get_current_version()
        assert version > 0
        print(f"✓ Migrations ran successfully (version: {version})")
        
        # Check pending migrations (should be none)
        pending = await migrations.get_pending_migrations()
        assert len(pending) == 0
        print("✓ No pending migrations")
        
        await connection.close()
        print("✅ Migration tests passed!")
        
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


async def main():
    """Run all database tests."""
    print("=" * 50)
    print("Database Component Tests")
    print("=" * 50)
    
    await test_database_creation()
    await test_encryption()
    await test_migrations()
    
    print("\n" + "=" * 50)
    print("🎉 All database tests completed successfully!")
    print("=" * 50)


if __name__ == "__main__":
    asyncio.run(main())