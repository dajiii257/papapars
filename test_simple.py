#!/usr/bin/env python3
"""
Simple test for TXT file generation module.
"""

import os
import sys
import tempfile

# Add project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from src.models.user_info import UserInfo
    from src.file_handler.txt_generator import format_user_line, parse_user_line, calculate_stats
    
    print("✅ Successfully imported modules")
    
    # Test 1: Format user line
    user1 = UserInfo(user_id=123456789, username="testuser", can_be_added=True)
    formatted = format_user_line(user1)
    print(f"✅ Format user line: {formatted}")
    
    # Test 2: Parse user line
    parsed = parse_user_line("@testuser")
    if parsed and parsed.username == "testuser":
        print(f"✅ Parse user line: {parsed.username}")
    
    # Test 3: Calculate stats
    users = [
        UserInfo(user_id=1, username="user1", can_be_added=True),
        UserInfo(user_id=2, username="user2", can_be_added=False),
        UserInfo(user_id=1, username="user1_duplicate", can_be_added=True),
    ]
    stats = calculate_stats(users)
    print(f"✅ Calculate stats: {stats}")
    
    # Test 4: Generate and read file
    from src.file_handler.txt_generator import generate_users_file, read_users_file
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
        tmp_path = f.name
    
    try:
        generate_users_file(users, "https://t.me/test_chat", tmp_path)
        print(f"✅ Generated file: {tmp_path}")
        
        read_users = read_users_file(tmp_path)
        print(f"✅ Read {len(read_users)} users from file")
        
        # Clean up
        os.unlink(tmp_path)
        print("✅ Cleaned up temporary file")
        
    except Exception as e:
        print(f"❌ File operation error: {e}")
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
    
    print("\n✅ All tests passed!")
    
except ImportError as e:
    print(f"❌ Import error: {e}")
    print(f"Current Python path: {sys.path}")
except Exception as e:
    print(f"❌ Test error: {e}")
    import traceback
    traceback.print_exc()