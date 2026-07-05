"""
Chat Information Model

Represents a Telegram chat/group/channel.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, Any
import re


@dataclass
class ChatInfo:
    """Represents a Telegram chat/group/channel."""
    
    # Identification
    chat_id: int
    username: Optional[str]
    title: Optional[str]
    invite_link: Optional[str]
    
    # Characteristics
    chat_type: str  # 'private', 'group', 'supergroup', 'channel'
    member_count: Optional[int]
    is_accessible: bool
    
    # Session context (no defaults - must come before fields with defaults)
    accessed_via_session: str  # which session was used to access
    last_accessed: datetime
    
    # Fields with defaults must come last
    permissions: Dict[str, bool] = field(default_factory=dict)  # view, send messages, etc.
    
    def validate(self) -> Dict[str, str]:
        """Validate the ChatInfo instance.
        
        Returns:
            Dict[str, str]: Dictionary of validation errors, empty if valid.
        """
        errors = {}
        
        # Validate chat_id
        if not isinstance(self.chat_id, int):
            errors['chat_id'] = "Chat ID must be an integer"
        
        # Validate username if present
        if self.username is not None:
            if not isinstance(self.username, str):
                errors['username'] = "Username must be a string"
            elif not re.match(r'^[a-zA-Z0-9_]{5,32}$', self.username):
                errors['username'] = "Invalid username format"
        
        # Validate title if present
        if self.title is not None and not isinstance(self.title, str):
            errors['title'] = "Title must be a string"
        
        # Validate invite_link if present
        if self.invite_link is not None:
            if not isinstance(self.invite_link, str):
                errors['invite_link'] = "Invite link must be a string"
            elif not self.invite_link.startswith(('https://t.me/', 'https://telegram.me/')):
                errors['invite_link'] = "Invalid Telegram invite link format"
        
        # Validate chat_type
        valid_chat_types = {'private', 'group', 'supergroup', 'channel'}
        if self.chat_type not in valid_chat_types:
            errors['chat_type'] = f"Invalid chat type. Must be one of: {valid_chat_types}"
        
        # Validate member_count if present
        if self.member_count is not None:
            if not isinstance(self.member_count, int):
                errors['member_count'] = "Member count must be an integer"
            elif self.member_count < 0:
                errors['member_count'] = "Member count cannot be negative"
        
        # Validate is_accessible
        if not isinstance(self.is_accessible, bool):
            errors['is_accessible'] = "is_accessible must be a boolean"
        
        # Validate permissions
        if not isinstance(self.permissions, dict):
            errors['permissions'] = "Permissions must be a dictionary"
        else:
            for key, value in self.permissions.items():
                if not isinstance(key, str):
                    errors['permissions'] = f"Permission key must be a string: {key}"
                    break
                if not isinstance(value, bool):
                    errors['permissions'] = f"Permission value must be boolean: {key}"
                    break
        
        # Validate accessed_via_session
        if not isinstance(self.accessed_via_session, str):
            errors['accessed_via_session'] = "Session ID must be a string"
        elif not self.accessed_via_session.strip():
            errors['accessed_via_session'] = "Session ID cannot be empty"
        
        # Validate last_accessed
        if not isinstance(self.last_accessed, datetime):
            errors['last_accessed'] = "Last accessed must be a datetime"
        
        return errors
    
    def is_valid(self) -> bool:
        """Check if the ChatInfo instance is valid.
        
        Returns:
            bool: True if valid, False otherwise.
        """
        return not bool(self.validate())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert ChatInfo instance to dictionary for serialization.
        
        Returns:
            Dict[str, Any]: Dictionary representation.
        """
        result = {
            'chat_id': self.chat_id,
            'username': self.username,
            'title': self.title,
            'invite_link': self.invite_link,
            'chat_type': self.chat_type,
            'member_count': self.member_count,
            'is_accessible': self.is_accessible,
            'permissions': self.permissions,
            'accessed_via_session': self.accessed_via_session,
            'last_accessed': self.last_accessed.isoformat(),
        }
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ChatInfo':
        """Create ChatInfo instance from dictionary.
        
        Args:
            data: Dictionary representation of ChatInfo.
            
        Returns:
            ChatInfo: Instance created from dictionary.
        """
        # Handle datetime fields
        last_accessed = data.get('last_accessed')
        if isinstance(last_accessed, str):
            last_accessed = datetime.fromisoformat(last_accessed)
        
        return cls(
            chat_id=data['chat_id'],
            username=data.get('username'),
            title=data.get('title'),
            invite_link=data.get('invite_link'),
            chat_type=data['chat_type'],
            member_count=data.get('member_count'),
            is_accessible=data.get('is_accessible', False),
            permissions=data.get('permissions', {}),
            accessed_via_session=data['accessed_via_session'],
            last_accessed=last_accessed,
        )
    
    def has_permission(self, permission: str) -> bool:
        """Check if chat has specific permission.
        
        Args:
            permission: Permission to check.
            
        Returns:
            bool: True if permission is granted, False otherwise.
        """
        return self.permissions.get(permission, False)
    
    def get_chat_link(self) -> Optional[str]:
        """Get the chat link for user-friendly display.
        
        Returns:
            Optional[str]: Chat link if available, None otherwise.
        """
        if self.username:
            return f"https://t.me/{self.username}"
        elif self.invite_link:
            return self.invite_link
        return None
    
    def is_supergroup(self) -> bool:
        """Check if chat is a supergroup.
        
        Returns:
            bool: True if chat_type is 'supergroup', False otherwise.
        """
        return self.chat_type == 'supergroup'
    
    def is_channel(self) -> bool:
        """Check if chat is a channel.
        
        Returns:
            bool: True if chat_type is 'channel', False otherwise.
        """
        return self.chat_type == 'channel'
    
    def is_group(self) -> bool:
        """Check if chat is a group (including supergroup).
        
        Returns:
            bool: True if chat_type is 'group' or 'supergroup', False otherwise.
        """
        return self.chat_type in {'group', 'supergroup'}
    
    def __str__(self) -> str:
        """String representation of ChatInfo.
        
        Returns:
            str: Formatted string representation.
        """
        parts = []
        
        if self.title:
            parts.append(f'"{self.title}"')
        
        if self.username:
            parts.append(f"(@{self.username})")
        
        parts.append(f"[{self.chat_type}]")
        
        if self.member_count is not None:
            parts.append(f"Members: {self.member_count}")
        
        if not self.is_accessible:
            parts.append("[inaccessible]")
        
        return " ".join(parts)