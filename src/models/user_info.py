"""
User Information Model

Represents a Telegram user for parsing/inviting operations.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, Any
import re


@dataclass
class UserInfo:
    """Represents a Telegram user for parsing/inviting operations."""
    
    # Primary identifiers
    user_id: int
    username: Optional[str]
    
    # Metadata
    first_name: Optional[str]
    last_name: Optional[str]
    
    # Status information
    can_be_added: bool = True
    last_seen: Optional[datetime] = None
    is_bot: bool = False
    
    # Operation tracking
    parsed_from: Optional[str] = None  # source chat
    parsed_at: Optional[datetime] = None
    invited_to: Optional[str] = None  # target chat
    invited_at: Optional[datetime] = None
    invitation_status: Optional[str] = None  # 'success', 'failed', 'pending'
    
    def validate(self) -> Dict[str, str]:
        """Validate the UserInfo instance.
        
        Returns:
            Dict[str, str]: Dictionary of validation errors, empty if valid.
        """
        errors = {}
        
        # Validate user_id
        if not isinstance(self.user_id, int):
            errors['user_id'] = "User ID must be an integer"
        elif self.user_id <= 0:
            errors['user_id'] = "User ID must be positive"
        
        # Validate username if present
        if self.username is not None:
            if not isinstance(self.username, str):
                errors['username'] = "Username must be a string"
            elif not re.match(r'^[a-zA-Z0-9_]{5,32}$', self.username):
                errors['username'] = "Invalid username format"
        
        # Validate first_name and last_name if present
        if self.first_name is not None and not isinstance(self.first_name, str):
            errors['first_name'] = "First name must be a string"
        
        if self.last_name is not None and not isinstance(self.last_name, str):
            errors['last_name'] = "Last name must be a string"
        
        # Validate invitation_status if present
        if self.invitation_status is not None:
            valid_statuses = {'success', 'failed', 'pending'}
            if self.invitation_status not in valid_statuses:
                errors['invitation_status'] = f"Invalid invitation status. Must be one of: {valid_statuses}"
        
        return errors
    
    def is_valid(self) -> bool:
        """Check if the UserInfo instance is valid.
        
        Returns:
            bool: True if valid, False otherwise.
        """
        return not bool(self.validate())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert UserInfo instance to dictionary for serialization.
        
        Returns:
            Dict[str, Any]: Dictionary representation.
        """
        result = {
            'user_id': self.user_id,
            'username': self.username,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'can_be_added': self.can_be_added,
            'is_bot': self.is_bot,
            'parsed_from': self.parsed_from,
            'invited_to': self.invited_to,
            'invitation_status': self.invitation_status,
        }
        
        # Convert datetime fields to ISO format
        if self.last_seen:
            result['last_seen'] = self.last_seen.isoformat()
        if self.parsed_at:
            result['parsed_at'] = self.parsed_at.isoformat()
        if self.invited_at:
            result['invited_at'] = self.invited_at.isoformat()
        
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'UserInfo':
        """Create UserInfo instance from dictionary.
        
        Args:
            data: Dictionary representation of UserInfo.
            
        Returns:
            UserInfo: Instance created from dictionary.
        """
        # Handle datetime fields
        last_seen = data.get('last_seen')
        parsed_at = data.get('parsed_at')
        invited_at = data.get('invited_at')
        
        if isinstance(last_seen, str):
            last_seen = datetime.fromisoformat(last_seen)
        if isinstance(parsed_at, str):
            parsed_at = datetime.fromisoformat(parsed_at)
        if isinstance(invited_at, str):
            invited_at = datetime.fromisoformat(invited_at)
        
        return cls(
            user_id=data['user_id'],
            username=data.get('username'),
            first_name=data.get('first_name'),
            last_name=data.get('last_name'),
            can_be_added=data.get('can_be_added', True),
            last_seen=last_seen,
            is_bot=data.get('is_bot', False),
            parsed_from=data.get('parsed_from'),
            parsed_at=parsed_at,
            invited_to=data.get('invited_to'),
            invited_at=invited_at,
            invitation_status=data.get('invitation_status'),
        )
    
    def __eq__(self, other: object) -> bool:
        """Check equality based on user_id.
        
        Args:
            other: Object to compare with.
            
        Returns:
            bool: True if user_ids are equal, False otherwise.
        """
        if not isinstance(other, UserInfo):
            return False
        return self.user_id == other.user_id
    
    def __hash__(self) -> int:
        """Hash based on user_id.
        
        Returns:
            int: Hash value.
        """
        return hash(self.user_id)
    
    def __str__(self) -> str:
        """String representation of UserInfo.
        
        Returns:
            str: Formatted string representation.
        """
        parts = []
        
        if self.username:
            parts.append(f"@{self.username}")
        else:
            parts.append(str(self.user_id))
        
        if self.first_name:
            parts.append(f"({self.first_name}")
            if self.last_name:
                parts.append(f"{self.last_name})")
            else:
                parts.append(")")
        
        if not self.can_be_added:
            parts.append("[cannot_add]")
        
        if self.is_bot:
            parts.append("[bot]")
        
        return " ".join(parts)