#!/usr/bin/env python3
"""
Test script for verifying data model implementations.
"""

import sys
import os
from datetime import datetime

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from models import (
    UserInfo, ChatInfo, Session, OperationState,
    InlineMenu, InlineButton, ParseResult, InviteResult
)


def test_user_info():
    """Test UserInfo data model."""
    print("Testing UserInfo...")
    
    # Create a user
    user = UserInfo(
        user_id=123456789,
        username="test_user",
        first_name="Test",
        last_name="User",
        can_be_added=True,
        last_seen=datetime.now(),
        is_bot=False,
        parsed_from="test_chat",
        parsed_at=datetime.now(),
        invitation_status="pending"
    )
    
    # Test validation
    errors = user.validate()
    assert not errors, f"UserInfo validation errors: {errors}"
    assert user.is_valid()
    
    # Test serialization/deserialization
    user_dict = user.to_dict()
    user_from_dict = UserInfo.from_dict(user_dict)
    assert user.user_id == user_from_dict.user_id
    assert user.username == user_from_dict.username
    
    # Test string representation
    str_repr = str(user)
    assert "@test_user" in str_repr or "123456789" in str_repr
    
    print("  ✓ UserInfo tests passed")


def test_chat_info():
    """Test ChatInfo data model."""
    print("Testing ChatInfo...")
    
    # Create a chat
    chat = ChatInfo(
        chat_id=-1001234567890,
        username="test_chat",
        title="Test Chat",
        invite_link="https://t.me/test_chat",
        chat_type="supergroup",
        member_count=1000,
        is_accessible=True,
        permissions={"view": True, "send_messages": True},
        accessed_via_session="session_123",
        last_accessed=datetime.now()
    )
    
    # Test validation
    errors = chat.validate()
    assert not errors, f"ChatInfo validation errors: {errors}"
    assert chat.is_valid()
    
    # Test serialization/deserialization
    chat_dict = chat.to_dict()
    chat_from_dict = ChatInfo.from_dict(chat_dict)
    assert chat.chat_id == chat_from_dict.chat_id
    assert chat.username == chat_from_dict.username
    
    # Test helper methods
    assert chat.is_supergroup()
    assert chat.is_group()
    assert not chat.is_channel()
    assert chat.get_chat_link() == "https://t.me/test_chat"
    assert chat.has_permission("view")
    
    print("  ✓ ChatInfo tests passed")


def test_session():
    """Test Session data model."""
    print("Testing Session...")
    
    # Create a session
    session = Session.create_new("+79001234567")
    
    # Test validation
    errors = session.validate()
    assert not errors, f"Session validation errors: {errors}"
    assert session.is_valid()
    
    # Test helper methods
    assert session.can_accept_more_invitations()
    assert session.get_remaining_invitations() == 50
    
    # Mark as used
    session.mark_used(10)
    assert session.invitations_today == 10
    assert session.get_remaining_invitations() == 40
    
    # Test serialization/deserialization
    session_dict = session.to_dict()
    session_from_dict = Session.from_dict(session_dict)
    assert session.id == session_from_dict.id
    
    print("  ✓ Session tests passed")


def test_operation_state():
    """Test OperationState data model."""
    print("Testing OperationState...")
    
    # Create an operation
    operation = OperationState.create_new(
        user_id=123456,
        operation_type="parse_members",
        total_items=1000
    )
    
    # Test validation
    errors = operation.validate()
    assert not errors, f"OperationState validation errors: {errors}"
    assert operation.is_valid()
    
    # Test state transitions
    operation.mark_running()
    assert operation.is_running()
    
    operation.update_progress(500, successful={"user_id": 123})
    assert operation.progress == 0.5
    
    operation.mark_completed()
    assert operation.is_completed()
    assert operation.progress == 1.0
    
    # Test serialization/deserialization
    operation_dict = operation.to_dict()
    operation_from_dict = OperationState.from_dict(operation_dict)
    assert operation.operation_id == operation_from_dict.operation_id
    
    print("  ✓ OperationState tests passed")


def test_inline_interface():
    """Test InlineMenu and InlineButton data models."""
    print("Testing InlineInterface...")
    
    # Create buttons
    button1 = InlineButton(
        text="Parse Members",
        callback_data="parse_members",
        emoji="👥",
        color="primary"
    )
    
    button2 = InlineButton(
        text="Cancel",
        callback_data="cancel",
        emoji="❌",
        color="danger",
        requires_confirmation=True,
        confirmation_text="Are you sure?"
    )
    
    # Test button validation
    errors = button1.validate()
    assert not errors, f"InlineButton validation errors: {errors}"
    assert button1.is_valid()
    
    # Create menu
    menu = InlineMenu.create_new(
        title="Main Menu",
        description="Select an operation",
        buttons=[button1, button2],
        layout=[1, 1],
        parent_menu=None,
        back_button=False
    )
    
    # Test menu validation
    errors = menu.validate()
    assert not errors, f"InlineMenu validation errors: {errors}"
    assert menu.is_valid()
    
    # Test helper methods
    assert not menu.is_expired()
    assert menu.get_button("parse_members") == button1
    
    # Test serialization/deserialization
    menu_dict = menu.to_dict()
    menu_from_dict = InlineMenu.from_dict(menu_dict)
    assert menu.menu_id == menu_from_dict.menu_id
    
    print("  ✓ InlineInterface tests passed")


def test_parse_result():
    """Test ParseResult data model."""
    print("Testing ParseResult...")
    
    # Create users
    users = [
        UserInfo(user_id=1, username="user1"),
        UserInfo(user_id=2, username="user2"),
        UserInfo(user_id=1, username="user1"),  # Duplicate
    ]
    
    # Create successful result
    result = ParseResult.create_success(
        users=users,
        total_parsed=3,
        unique_users=2,
        duplicates_skipped=1,
        file_path="/tmp/users.txt",
        duration=5.5
    )
    
    # Test validation
    errors = result.validate()
    assert not errors, f"ParseResult validation errors: {errors}"
    assert result.is_valid()
    
    # Test helper methods
    assert result.get_success_rate() == 2/3
    assert set(result.get_user_ids()) == {1, 2}
    assert result.get_usernames() == ["user1", "user2"]
    
    # Create failure result
    fail_result = ParseResult.create_failure(
        error_message="Chat not found",
        duration=2.0
    )
    assert not fail_result.success
    
    # Test serialization/deserialization
    result_dict = result.to_dict()
    result_from_dict = ParseResult.from_dict(result_dict)
    assert result.total_parsed == result_from_dict.total_parsed
    
    print("  ✓ ParseResult tests passed")


def test_invite_result():
    """Test InviteResult data model."""
    print("Testing InviteResult...")
    
    # Create successful result
    result = InviteResult.create_success(
        invited=45,
        failed=5,
        skipped=10,
        sessions_used=["session1", "session2"],
        invitations_per_session={"session1": 30, "session2": 20},
        error_messages=["User privacy settings"],
        duration=120.5
    )
    
    # Test validation
    errors = result.validate()
    assert not errors, f"InviteResult validation errors: {errors}"
    assert result.is_valid()
    
    # Test helper methods
    assert result.get_success_rate() == 45/50
    assert result.get_total_invitations() == 50
    assert result.get_avg_invitations_per_session() == 25.0
    assert result.get_most_used_session() == "session1"
    
    # Create failure result
    fail_result = InviteResult.create_failure(
        error_messages=["No available sessions"],
        duration=5.0
    )
    assert not fail_result.success
    
    # Test serialization/deserialization
    result_dict = result.to_dict()
    result_from_dict = InviteResult.from_dict(result_dict)
    assert result.invited == result_from_dict.invited
    
    print("  ✓ InviteResult tests passed")


def main():
    """Run all tests."""
    print("Running data model tests...\n")
    
    try:
        test_user_info()
        test_chat_info()
        test_session()
        test_operation_state()
        test_inline_interface()
        test_parse_result()
        test_invite_result()
        
        print("\n✅ All data model tests passed!")
        return 0
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())