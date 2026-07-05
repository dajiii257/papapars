"""
Parse Result Data Model

Represents the result of a parsing operation.
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from .user_info import UserInfo


@dataclass
class ParseResult:
    """Represents the result of a parsing operation."""
    
    success: bool
    users: List[UserInfo]
    total_parsed: int
    unique_users: int
    duplicates_skipped: int
    file_path: Optional[str]
    error_message: Optional[str]
    duration: float
    
    def validate(self) -> Dict[str, str]:
        """Validate the ParseResult instance.
        
        Returns:
            Dict[str, str]: Dictionary of validation errors, empty if valid.
        """
        errors = {}
        
        # Validate success
        if not isinstance(self.success, bool):
            errors['success'] = "Success must be a boolean"
        
        # Validate users
        if not isinstance(self.users, list):
            errors['users'] = "Users must be a list"
        else:
            for i, user in enumerate(self.users):
                if not isinstance(user, UserInfo):
                    errors[f'users[{i}]'] = "User must be a UserInfo instance"
                    break
                user_errors = user.validate()
                if user_errors:
                    errors[f'users[{i}]'] = f"User validation failed: {user_errors}"
                    break
        
        # Validate total_parsed
        if not isinstance(self.total_parsed, int):
            errors['total_parsed'] = "Total parsed must be an integer"
        elif self.total_parsed < 0:
            errors['total_parsed'] = "Total parsed cannot be negative"
        
        # Validate unique_users
        if not isinstance(self.unique_users, int):
            errors['unique_users'] = "Unique users must be an integer"
        elif self.unique_users < 0:
            errors['unique_users'] = "Unique users cannot be negative"
        elif self.unique_users > self.total_parsed:
            errors['unique_users'] = "Unique users cannot exceed total parsed"
        
        # Validate duplicates_skipped
        if not isinstance(self.duplicates_skipped, int):
            errors['duplicates_skipped'] = "Duplicates skipped must be an integer"
        elif self.duplicates_skipped < 0:
            errors['duplicates_skipped'] = "Duplicates skipped cannot be negative"
        elif self.duplicates_skipped > self.total_parsed:
            errors['duplicates_skipped'] = "Duplicates skipped cannot exceed total parsed"
        
        # Validate consistency between fields
        if self.success:
            if self.total_parsed != len(self.users):
                errors['consistency'] = f"Total parsed ({self.total_parsed}) doesn't match users list length ({len(self.users)})"
            
            expected_unique = len(set(user.user_id for user in self.users))
            if self.unique_users != expected_unique:
                errors['unique_users'] = f"Unique users ({self.unique_users}) doesn't match actual unique count ({expected_unique})"
            
            if self.total_parsed != self.unique_users + self.duplicates_skipped:
                errors['consistency'] = f"Total parsed ({self.total_parsed}) doesn't equal unique users ({self.unique_users}) + duplicates skipped ({self.duplicates_skipped})"
        
        # Validate file_path if success is True
        if self.success and self.file_path is None:
            errors['file_path'] = "File path is required when success is True"
        
        if self.file_path is not None:
            if not isinstance(self.file_path, str):
                errors['file_path'] = "File path must be a string"
            elif not self.file_path.strip():
                errors['file_path'] = "File path cannot be empty"
        
        # Validate error_message
        if self.error_message is not None:
            if not isinstance(self.error_message, str):
                errors['error_message'] = "Error message must be a string"
        
        # Validate duration
        if not isinstance(self.duration, float):
            errors['duration'] = "Duration must be a float"
        elif self.duration < 0.0:
            errors['duration'] = "Duration cannot be negative"
        
        return errors
    
    def is_valid(self) -> bool:
        """Check if the ParseResult instance is valid.
        
        Returns:
            bool: True if valid, False otherwise.
        """
        return not bool(self.validate())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert ParseResult instance to dictionary for serialization.
        
        Returns:
            Dict[str, Any]: Dictionary representation.
        """
        result = {
            'success': self.success,
            'users': [user.to_dict() for user in self.users],
            'total_parsed': self.total_parsed,
            'unique_users': self.unique_users,
            'duplicates_skipped': self.duplicates_skipped,
            'file_path': self.file_path,
            'error_message': self.error_message,
            'duration': self.duration,
        }
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ParseResult':
        """Create ParseResult instance from dictionary.
        
        Args:
            data: Dictionary representation of ParseResult.
            
        Returns:
            ParseResult: Instance created from dictionary.
        """
        # Convert user dictionaries to UserInfo instances
        users = [UserInfo.from_dict(user_data) for user_data in data.get('users', [])]
        
        return cls(
            success=data['success'],
            users=users,
            total_parsed=data['total_parsed'],
            unique_users=data['unique_users'],
            duplicates_skipped=data['duplicates_skipped'],
            file_path=data.get('file_path'),
            error_message=data.get('error_message'),
            duration=data['duration'],
        )
    
    @classmethod
    def create_success(
        cls,
        users: List[UserInfo],
        total_parsed: int,
        unique_users: int,
        duplicates_skipped: int,
        file_path: str,
        duration: float
    ) -> 'ParseResult':
        """Create a successful ParseResult instance.
        
        Args:
            users: List of parsed users.
            total_parsed: Total number of users parsed.
            unique_users: Number of unique users.
            duplicates_skipped: Number of duplicates skipped.
            file_path: Path to the generated TXT file.
            duration: Operation duration in seconds.
            
        Returns:
            ParseResult: Successful ParseResult instance.
        """
        return cls(
            success=True,
            users=users,
            total_parsed=total_parsed,
            unique_users=unique_users,
            duplicates_skipped=duplicates_skipped,
            file_path=file_path,
            error_message=None,
            duration=duration,
        )
    
    @classmethod
    def create_failure(
        cls,
        error_message: str,
        duration: float
    ) -> 'ParseResult':
        """Create a failed ParseResult instance.
        
        Args:
            error_message: Error message describing the failure.
            duration: Operation duration in seconds.
            
        Returns:
            ParseResult: Failed ParseResult instance.
        """
        return cls(
            success=False,
            users=[],
            total_parsed=0,
            unique_users=0,
            duplicates_skipped=0,
            file_path=None,
            error_message=error_message,
            duration=duration,
        )
    
    def get_summary(self) -> Dict[str, Any]:
        """Get operation summary.
        
        Returns:
            Dict[str, Any]: Operation summary.
        """
        return {
            'success': self.success,
            'total_parsed': self.total_parsed,
            'unique_users': self.unique_users,
            'duplicates_skipped': self.duplicates_skipped,
            'has_file': self.file_path is not None,
            'error_message': self.error_message,
            'duration_seconds': round(self.duration, 2),
        }
    
    def get_user_ids(self) -> List[int]:
        """Get list of user IDs from parsed users.
        
        Returns:
            List[int]: List of user IDs.
        """
        return [user.user_id for user in self.users]
    
    def get_usernames(self) -> List[str]:
        """Get list of usernames from parsed users (excluding None).
        
        Returns:
            List[str]: List of usernames.
        """
        return [user.username for user in self.users if user.username is not None]
    
    def get_success_rate(self) -> float:
        """Get success rate (unique users / total parsed).
        
        Returns:
            float: Success rate from 0.0 to 1.0.
        """
        if self.total_parsed == 0:
            return 0.0
        return self.unique_users / self.total_parsed
    
    def __str__(self) -> str:
        """String representation of ParseResult.
        
        Returns:
            str: Formatted string representation.
        """
        if self.success:
            status = "✅ SUCCESS"
            details = [
                f"Parsed: {self.total_parsed} users",
                f"Unique: {self.unique_users}",
                f"Duplicates skipped: {self.duplicates_skipped}",
                f"Duration: {self.duration:.2f}s",
            ]
            
            if self.file_path:
                details.append(f"File: {self.file_path}")
        else:
            status = "❌ FAILED"
            details = [
                f"Error: {self.error_message}",
                f"Duration: {self.duration:.2f}s",
            ]
        
        return f"{status} | " + " | ".join(details)