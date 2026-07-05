"""
Tests for the TXT file generation module.
"""

import os
import tempfile
import pytest
from datetime import datetime

from src.file_handler.txt_generator import (
    generate_users_file,
    read_users_file,
    validate_file_format,
    format_user_line,
    parse_user_line,
    generate_metadata,
    calculate_stats,
    split_large_file,
    merge_files,
)
from src.models.user_info import UserInfo


def create_test_users() -> list[UserInfo]:
    """Create test UserInfo objects for testing."""
    return [
        UserInfo(user_id=123456789, username="user1", can_be_added=True),
        UserInfo(user_id=987654321, username="user2", can_be_added=True),
        UserInfo(user_id=555555555, username=None, can_be_added=True),
        UserInfo(user_id=111111111, username="user3", can_be_added=False),
        UserInfo(user_id=222222222, username="user4", can_be_added=True, is_bot=True),
        UserInfo(user_id=123456789, username="user1_duplicate", can_be_added=True),  # Duplicate user_id
    ]


class TestTxtGenerator:
    """Test suite for TXT file generation functionality."""
    
    def test_format_user_line(self):
        """Test formatting UserInfo objects as TXT file lines."""
        # User with username, can be added
        user1 = UserInfo(user_id=123456789, username="testuser", can_be_added=True)
        assert format_user_line(user1) == "@testuser"
        
        # User with username, cannot be added
        user2 = UserInfo(user_id=987654321, username="privateuser", can_be_added=False)
        assert format_user_line(user2) == "@privateuser  # cannot_add - настройки приватности пользователя"
        
        # User without username, can be added
        user3 = UserInfo(user_id=555555555, username=None, can_be_added=True)
        assert format_user_line(user3) == "555555555  # user_id (без username)"
        
        # User without username, cannot be added
        user4 = UserInfo(user_id=666666666, username=None, can_be_added=False)
        expected = "666666666  # user_id (без username) - cannot_add - настройки приватности пользователя"
        assert format_user_line(user4) == expected
    
    def test_parse_user_line(self):
        """Test parsing TXT file lines into UserInfo objects."""
        # Username line
        user = parse_user_line("@testuser")
        assert user is not None
        assert user.username == "testuser"
        assert user.can_be_added
        
        # User ID line
        user = parse_user_line("123456789")
        assert user is not None
        assert user.user_id == 123456789
        assert user.username is None
        assert user.can_be_added
        
        # User ID with comment
        user = parse_user_line("987654321  # user_id (без username)")
        assert user is not None
        assert user.user_id == 987654321
        assert user.username is None
        assert user.can_be_added
        
        # Username with cannot_add comment
        user = parse_user_line("@privateuser  # cannot_add - настройки приватности пользователя")
        assert user is not None
        assert user.username == "privateuser"
        assert not user.can_be_added
        
        # Invalid lines
        assert parse_user_line("") is None
        assert parse_user_line("# comment") is None
        assert parse_user_line("not_a_number") is None
        assert parse_user_line("@user@name") is None  # Invalid username format
    
    def test_generate_metadata(self):
        """Test metadata header generation."""
        source_chat = "https://t.me/test_chat"
        stats = {
            'total_users': 1250,
            'unique_users': 1245,
            'duplicates_skipped': 5,
            'cannot_add_count': 3,
            'bot_count': 2,
        }
        
        metadata = generate_metadata(source_chat, stats)
        
        # Check required metadata lines
        assert "# Source: https://t.me/test_chat" in metadata
        assert "# Total Users: 1250" in metadata
        assert "# Unique Users: 1245" in metadata
        assert "# Duplicates Skipped: 5" in metadata
        assert "# Cannot Add: 3" in metadata
        assert "# Bots: 2" in metadata
        
        # Check timestamp format
        lines = metadata.split('\n')
        for line in lines:
            if line.startswith("# Parsed: "):
                timestamp_str = line.replace("# Parsed: ", "")
                try:
                    datetime.strptime(timestamp_str, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    pytest.fail(f"Invalid timestamp format: {timestamp_str}")
    
    def test_calculate_stats(self):
        """Test statistics calculation."""
        users = create_test_users()
        stats = calculate_stats(users)
        
        assert stats['total_users'] == 6
        assert stats['unique_users'] == 5  # One duplicate user_id
        assert stats['duplicates_skipped'] == 1
        assert stats['cannot_add_count'] == 1  # user3 cannot be added
        assert stats['bot_count'] == 1  # user4 is a bot
    
    def test_generate_and_read_file(self):
        """Test generating and reading a TXT file."""
        users = create_test_users()
        source_chat = "https://t.me/test_chat"
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as tmp:
            tmp_path = tmp.name
        
        try:
            # Generate file
            output_path = generate_users_file(users, source_chat, tmp_path)
            assert os.path.exists(output_path)
            
            # Validate file format
            assert validate_file_format(output_path)
            
            # Read file back
            read_users = read_users_file(output_path)
            
            # Check that we read the correct number of unique users
            assert len(read_users) == 5  # Should skip duplicate
            
            # Check that user ordering and data is preserved
            # (Note: duplicates are skipped, so we can't compare directly)
            read_user_ids = {user.user_id for user in read_users}
            expected_user_ids = {123456789, 987654321, 555555555, 111111111, 222222222}
            assert read_user_ids == expected_user_ids
            
            # Check that cannot_add status is preserved
            for user in read_users:
                if user.user_id == 111111111:
                    assert not user.can_be_added
                else:
                    assert user.can_be_added
            
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    def test_generate_file_empty_users(self):
        """Test generating file with empty users list."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as tmp:
            tmp_path = tmp.name
        
        try:
            with pytest.raises(ValueError, match="Cannot generate file: users list is empty"):
                generate_users_file([], "https://t.me/test_chat", tmp_path)
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    def test_read_file_not_found(self):
        """Test reading non-existent file."""
        with pytest.raises(FileNotFoundError):
            read_users_file("/nonexistent/path/file.txt")
    
    def test_validate_file_invalid_utf8(self):
        """Test validating non-UTF-8 file."""
        # Create a file with invalid UTF-8 bytes
        with tempfile.NamedTemporaryFile(mode='wb', suffix='.txt', delete=False) as tmp:
            tmp.write(b'\xff\xfe\x00\x00')  # Invalid UTF-8
            tmp_path = tmp.name
        
        try:
            assert not validate_file_format(tmp_path)
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    def test_validate_file_empty(self):
        """Test validating empty file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as tmp:
            tmp_path = tmp.name
        
        try:
            assert not validate_file_format(tmp_path)
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    def test_split_large_file(self):
        """Test splitting a large file into multiple parts."""
        # Create a test file with many users
        users = []
        for i in range(100):
            users.append(UserInfo(user_id=i+1, username=f"user{i}", can_be_added=True))
        
        source_chat = "https://t.me/large_chat"
        
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create input file
            input_path = os.path.join(tmpdir, "large_file.txt")
            generate_users_file(users, source_chat, input_path)
            
            # Split into files with max 30 users each
            output_dir = os.path.join(tmpdir, "split")
            split_files = split_large_file(input_path, output_dir, max_users_per_file=30)
            
            # Check number of split files
            expected_files = 4  # 100 users / 30 per file = 4 files (30, 30, 30, 10)
            assert len(split_files) == expected_files
            
            # Check all split files exist
            for file_path in split_files:
                assert os.path.exists(file_path)
                assert validate_file_format(file_path)
            
            # Verify total user count across split files
            total_users = 0
            for file_path in split_files:
                file_users = read_users_file(file_path)
                total_users += len(file_users)
            
            assert total_users == 100
    
    def test_merge_files(self):
        """Test merging multiple files into one."""
        # Create test files
        users1 = [
            UserInfo(user_id=1, username="user1", can_be_added=True),
            UserInfo(user_id=2, username="user2", can_be_added=True),
        ]
        
        users2 = [
            UserInfo(user_id=3, username="user3", can_be_added=False),
            UserInfo(user_id=4, username="user4", can_be_added=True),
        ]
        
        users3 = [
            UserInfo(user_id=2, username="user2_duplicate", can_be_added=True),  # Duplicate of user2
            UserInfo(user_id=5, username="user5", can_be_added=True),
        ]
        
        with tempfile.TemporaryDirectory() as tmpdir:
            # Generate test files
            file1 = os.path.join(tmpdir, "file1.txt")
            file2 = os.path.join(tmpdir, "file2.txt")
            file3 = os.path.join(tmpdir, "file3.txt")
            output_file = os.path.join(tmpdir, "merged.txt")
            
            generate_users_file(users1, "chat1", file1)
            generate_users_file(users2, "chat2", file2)
            generate_users_file(users3, "chat3", file3)
            
            # Merge files
            merge_files([file1, file2, file3], output_file)
            
            # Check merged file
            assert os.path.exists(output_file)
            assert validate_file_format(output_file)
            
            merged_users = read_users_file(output_file)
            
            # Should have 5 unique users (user2 duplicate skipped)
            assert len(merged_users) == 5
            
            # Check all unique users are present
            merged_user_ids = {user.user_id for user in merged_users}
            expected_user_ids = {1, 2, 3, 4, 5}
            assert merged_user_ids == expected_user_ids
            
            # Check that cannot_add status is preserved
            for user in merged_users:
                if user.user_id == 3:
                    assert not user.can_be_added
                else:
                    assert user.can_be_added
    
    def test_large_file_performance(self):
        """Test performance with large number of users."""
        # Create 5000 test users
        users = []
        for i in range(5000):
            users.append(
                UserInfo(
                    user_id=1000000 + i,
                    username=f"user_{i:04d}",
                    can_be_added=(i % 10 != 0),  # 10% cannot be added
                    is_bot=(i % 20 == 0),  # 5% are bots
                )
            )
        
        source_chat = "https://t.me/very_large_chat"
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as tmp:
            tmp_path = tmp.name
        
        try:
            import time
            
            # Time the file generation
            start_time = time.time()
            output_path = generate_users_file(users, source_chat, tmp_path)
            generation_time = time.time() - start_time
            
            # Check file was created
            assert os.path.exists(output_path)
            
            # File size should be reasonable
            file_size = os.path.getsize(output_path)
            # Rough estimate: 5000 users * ~30 bytes each = ~150KB
            assert file_size > 100000  # At least 100KB
            
            # Generation should be fast (under 5 seconds for 5000 users)
            assert generation_time < 5.0
            
            # Validate file format
            assert validate_file_format(output_path)
            
            # Read back and verify
            start_time = time.time()
            read_users = read_users_file(output_path)
            read_time = time.time() - start_time
            
            # Should read all users
            assert len(read_users) == 5000
            
            # Reading should also be fast
            assert read_time < 3.0
            
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)


if __name__ == "__main__":
    # Run tests
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    pytest.main([__file__, "-v"])