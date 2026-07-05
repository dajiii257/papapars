"""
Session Data Model

Represents a Telegram user session with health tracking.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import re
import uuid


@dataclass
class Session:
    """Represents a Telegram user session."""
    
    id: str
    phone_number: str  # masked in storage
    created_at: datetime
    last_used: datetime
    invitations_today: int
    is_active: bool
    health_score: float = 1.0  # 0.0-1.0 based on success rate
    
    def validate(self) -> Dict[str, str]:
        """Validate the Session instance.
        
        Returns:
            Dict[str, str]: Dictionary of validation errors, empty if valid.
        """
        errors = {}
        
        # Validate id
        if not isinstance(self.id, str):
            errors['id'] = "Session ID must be a string"
        elif not self.id.strip():
            errors['id'] = "Session ID cannot be empty"
        
        # Validate phone_number (masked format)
        if not isinstance(self.phone_number, str):
            errors['phone_number'] = "Phone number must be a string"
        elif not re.match(r'^\+\d{2,4}\*\*\*\*\*\d{2,4}$', self.phone_number):
            errors['phone_number'] = "Phone number must be in masked format (e.g., +7900*****67)"
        
        # Validate created_at
        if not isinstance(self.created_at, datetime):
            errors['created_at'] = "Created at must be a datetime"
        
        # Validate last_used
        if not isinstance(self.last_used, datetime):
            errors['last_used'] = "Last used must be a datetime"
        
        # Validate invitations_today
        if not isinstance(self.invitations_today, int):
            errors['invitations_today'] = "Invitations today must be an integer"
        elif self.invitations_today < 0:
            errors['invitations_today'] = "Invitations today cannot be negative"
        elif self.invitations_today > 100:  # Reasonable upper bound
            errors['invitations_today'] = "Invitations today exceeds reasonable limit"
        
        # Validate is_active
        if not isinstance(self.is_active, bool):
            errors['is_active'] = "is_active must be a boolean"
        
        # Validate health_score
        if not isinstance(self.health_score, float):
            errors['health_score'] = "Health score must be a float"
        elif self.health_score < 0.0 or self.health_score > 1.0:
            errors['health_score'] = "Health score must be between 0.0 and 1.0"
        
        return errors
    
    def is_valid(self) -> bool:
        """Check if the Session instance is valid.
        
        Returns:
            bool: True if valid, False otherwise.
        """
        return not bool(self.validate())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert Session instance to dictionary for serialization.
        
        Returns:
            Dict[str, Any]: Dictionary representation.
        """
        result = {
            'id': self.id,
            'phone_number': self.phone_number,
            'created_at': self.created_at.isoformat(),
            'last_used': self.last_used.isoformat(),
            'invitations_today': self.invitations_today,
            'is_active': self.is_active,
            'health_score': self.health_score,
        }
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Session':
        """Create Session instance from dictionary.
        
        Args:
            data: Dictionary representation of Session.
            
        Returns:
            Session: Instance created from dictionary.
        """
        # Handle datetime fields
        created_at = data.get('created_at')
        last_used = data.get('last_used')
        
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at)
        if isinstance(last_used, str):
            last_used = datetime.fromisoformat(last_used)
        
        return cls(
            id=data['id'],
            phone_number=data['phone_number'],
            created_at=created_at,
            last_used=last_used,
            invitations_today=data.get('invitations_today', 0),
            is_active=data.get('is_active', True),
            health_score=data.get('health_score', 1.0),
        )
    
    @classmethod
    def create_new(cls, phone_number: str) -> 'Session':
        """Create a new session instance.
        
        Args:
            phone_number: The phone number (will be masked).
            
        Returns:
            Session: New session instance.
        """
        # Mask the phone number
        if len(phone_number) >= 8:
            masked_phone = f"{phone_number[:4]}****{phone_number[-4:]}"
        else:
            masked_phone = phone_number
        
        now = datetime.now()
        return cls(
            id=str(uuid.uuid4()),
            phone_number=masked_phone,
            created_at=now,
            last_used=now,
            invitations_today=0,
            is_active=True,
            health_score=1.0,
        )
    
    def can_accept_more_invitations(self, daily_limit: int = 50) -> bool:
        """Check if session can accept more invitations today.
        
        Args:
            daily_limit: Maximum invitations per day per session.
            
        Returns:
            bool: True if can accept more invitations, False otherwise.
        """
        if not self.is_active:
            return False
        
        if self.invitations_today >= daily_limit:
            return False
        
        # Check if invitations were made today (reset at midnight)
        if self.last_used.date() < datetime.now().date():
            return True  # New day, reset counter
        
        return True
    
    def mark_used(self, invitations: int = 1) -> None:
        """Mark session as used for invitations.
        
        Args:
            invitations: Number of invitations made.
        """
        now = datetime.now()
        
        # Reset counter if it's a new day
        if self.last_used.date() < now.date():
            self.invitations_today = 0
        
        self.last_used = now
        self.invitations_today += invitations
        
        # Update health score based on usage
        if self.invitations_today > 0:
            # Simple health degradation based on usage
            usage_ratio = min(self.invitations_today / 50.0, 1.0)
            self.health_score = max(0.5, 1.0 - (usage_ratio * 0.3))
    
    def update_health_score(self, success_rate: float) -> None:
        """Update health score based on success rate.
        
        Args:
            success_rate: Success rate from 0.0 to 1.0.
        """
        if not 0.0 <= success_rate <= 1.0:
            raise ValueError("Success rate must be between 0.0 and 1.0")
        
        # Weighted update: 70% old score, 30% new success rate
        self.health_score = (self.health_score * 0.7) + (success_rate * 0.3)
    
    def reset_daily_counter(self) -> None:
        """Reset daily invitation counter."""
        self.invitations_today = 0
        self.last_used = datetime.now()
    
    def is_expired(self, max_age_days: int = 30) -> bool:
        """Check if session is expired.
        
        Args:
            max_age_days: Maximum age in days before expiration.
            
        Returns:
            bool: True if expired, False otherwise.
        """
        age = datetime.now() - self.created_at
        return age.days > max_age_days
    
    def get_remaining_invitations(self, daily_limit: int = 50) -> int:
        """Get remaining invitations for today.
        
        Args:
            daily_limit: Maximum invitations per day per session.
            
        Returns:
            int: Remaining invitations for today.
        """
        if not self.is_active:
            return 0
        
        # Reset if new day
        if self.last_used.date() < datetime.now().date():
            return daily_limit
        
        return max(0, daily_limit - self.invitations_today)
    
    def __str__(self) -> str:
        """String representation of Session.
        
        Returns:
            str: Formatted string representation.
        """
        status = "ACTIVE" if self.is_active else "INACTIVE"
        remaining = self.get_remaining_invitations()
        health_percent = int(self.health_score * 100)
        
        return (
            f"Session {self.id[:8]}... "
            f"[{status}] "
            f"Phone: {self.phone_number} "
            f"Invitations: {self.invitations_today}/50 "
            f"Remaining: {remaining} "
            f"Health: {health_percent}%"
        )