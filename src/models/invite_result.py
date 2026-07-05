"""
Invite Result Data Model

Represents the result of an invitation operation.
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any


@dataclass
class InviteResult:
    """Represents the result of an invitation operation."""
    
    success: bool
    invited: int
    failed: int
    skipped: int
    sessions_used: List[str]
    invitations_per_session: Dict[str, int]
    error_messages: List[str]
    duration: float
    
    def validate(self) -> Dict[str, str]:
        """Validate the InviteResult instance.
        
        Returns:
            Dict[str, str]: Dictionary of validation errors, empty if valid.
        """
        errors = {}
        
        # Validate success
        if not isinstance(self.success, bool):
            errors['success'] = "Success must be a boolean"
        
        # Validate invited
        if not isinstance(self.invited, int):
            errors['invited'] = "Invited must be an integer"
        elif self.invited < 0:
            errors['invited'] = "Invited cannot be negative"
        
        # Validate failed
        if not isinstance(self.failed, int):
            errors['failed'] = "Failed must be an integer"
        elif self.failed < 0:
            errors['failed'] = "Failed cannot be negative"
        
        # Validate skipped
        if not isinstance(self.skipped, int):
            errors['skipped'] = "Skipped must be an integer"
        elif self.skipped < 0:
            errors['skipped'] = "Skipped cannot be negative"
        
        # Validate total consistency
        total_attempted = self.invited + self.failed + self.skipped
        if total_attempted == 0 and self.success:
            errors['consistency'] = "Successful operation with zero attempts is invalid"
        
        # Validate sessions_used
        if not isinstance(self.sessions_used, list):
            errors['sessions_used'] = "Sessions used must be a list"
        else:
            for i, session_id in enumerate(self.sessions_used):
                if not isinstance(session_id, str):
                    errors[f'sessions_used[{i}]'] = "Session ID must be a string"
                    break
                if not session_id.strip():
                    errors[f'sessions_used[{i}]'] = "Session ID cannot be empty"
        
        # Validate invitations_per_session
        if not isinstance(self.invitations_per_session, dict):
            errors['invitations_per_session'] = "Invitations per session must be a dictionary"
        else:
            # Check that all keys are strings and values are integers
            for session_id, count in self.invitations_per_session.items():
                if not isinstance(session_id, str):
                    errors['invitations_per_session'] = f"Session ID must be string: {session_id}"
                    break
                if not isinstance(count, int):
                    errors['invitations_per_session'] = f"Invitation count must be integer: {session_id}"
                    break
                if count < 0:
                    errors['invitations_per_session'] = f"Invitation count cannot be negative: {session_id}"
                    break
            
            # Check that all sessions_used are in invitations_per_session
            for session_id in self.sessions_used:
                if session_id not in self.invitations_per_session:
                    errors['consistency'] = f"Session {session_id} used but not in invitations_per_session"
                    break
            
            # Check that total invitations match sum of invitations_per_session
            total_from_sessions = sum(self.invitations_per_session.values())
            if total_from_sessions != self.invited + self.failed:
                errors['consistency'] = f"Total from sessions ({total_from_sessions}) doesn't match invited+failed ({self.invited + self.failed})"
        
        # Validate error_messages
        if not isinstance(self.error_messages, list):
            errors['error_messages'] = "Error messages must be a list"
        else:
            for i, error_msg in enumerate(self.error_messages):
                if not isinstance(error_msg, str):
                    errors[f'error_messages[{i}]'] = "Error message must be a string"
                    break
        
        # Validate duration
        if not isinstance(self.duration, float):
            errors['duration'] = "Duration must be a float"
        elif self.duration < 0.0:
            errors['duration'] = "Duration cannot be negative"
        
        return errors
    
    def is_valid(self) -> bool:
        """Check if the InviteResult instance is valid.
        
        Returns:
            bool: True if valid, False otherwise.
        """
        return not bool(self.validate())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert InviteResult instance to dictionary for serialization.
        
        Returns:
            Dict[str, Any]: Dictionary representation.
        """
        result = {
            'success': self.success,
            'invited': self.invited,
            'failed': self.failed,
            'skipped': self.skipped,
            'sessions_used': self.sessions_used,
            'invitations_per_session': self.invitations_per_session,
            'error_messages': self.error_messages,
            'duration': self.duration,
        }
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'InviteResult':
        """Create InviteResult instance from dictionary.
        
        Args:
            data: Dictionary representation of InviteResult.
            
        Returns:
            InviteResult: Instance created from dictionary.
        """
        return cls(
            success=data['success'],
            invited=data['invited'],
            failed=data['failed'],
            skipped=data['skipped'],
            sessions_used=data.get('sessions_used', []),
            invitations_per_session=data.get('invitations_per_session', {}),
            error_messages=data.get('error_messages', []),
            duration=data['duration'],
        )
    
    @classmethod
    def create_success(
        cls,
        invited: int,
        failed: int,
        skipped: int,
        sessions_used: List[str],
        invitations_per_session: Dict[str, int],
        error_messages: List[str],
        duration: float
    ) -> 'InviteResult':
        """Create a successful InviteResult instance.
        
        Args:
            invited: Number of successful invitations.
            failed: Number of failed invitations.
            skipped: Number of skipped users.
            sessions_used: List of session IDs used.
            invitations_per_session: Dictionary mapping session ID to invitation count.
            error_messages: List of error messages encountered.
            duration: Operation duration in seconds.
            
        Returns:
            InviteResult: Successful InviteResult instance.
        """
        return cls(
            success=True,
            invited=invited,
            failed=failed,
            skipped=skipped,
            sessions_used=sessions_used,
            invitations_per_session=invitations_per_session,
            error_messages=error_messages,
            duration=duration,
        )
    
    @classmethod
    def create_failure(
        cls,
        error_messages: List[str],
        duration: float
    ) -> 'InviteResult':
        """Create a failed InviteResult instance.
        
        Args:
            error_messages: List of error messages describing the failure.
            duration: Operation duration in seconds.
            
        Returns:
            InviteResult: Failed InviteResult instance.
        """
        return cls(
            success=False,
            invited=0,
            failed=0,
            skipped=0,
            sessions_used=[],
            invitations_per_session={},
            error_messages=error_messages,
            duration=duration,
        )
    
    def get_summary(self) -> Dict[str, Any]:
        """Get operation summary.
        
        Returns:
            Dict[str, Any]: Operation summary.
        """
        total_attempted = self.invited + self.failed
        success_rate = self.invited / total_attempted if total_attempted > 0 else 0.0
        
        return {
            'success': self.success,
            'invited': self.invited,
            'failed': self.failed,
            'skipped': self.skipped,
            'total_attempted': total_attempted,
            'success_rate': round(success_rate, 3),
            'sessions_used': len(self.sessions_used),
            'error_count': len(self.error_messages),
            'duration_seconds': round(self.duration, 2),
        }
    
    def get_total_invitations(self) -> int:
        """Get total number of invitation attempts.
        
        Returns:
            int: Total invitations (invited + failed).
        """
        return self.invited + self.failed
    
    def get_success_rate(self) -> float:
        """Get success rate (invited / total attempted).
        
        Returns:
            float: Success rate from 0.0 to 1.0.
        """
        total_attempted = self.get_total_invitations()
        if total_attempted == 0:
            return 0.0
        return self.invited / total_attempted
    
    def get_avg_invitations_per_session(self) -> float:
        """Get average invitations per session.
        
        Returns:
            float: Average invitations per session.
        """
        if not self.sessions_used:
            return 0.0
        
        total_invitations = sum(self.invitations_per_session.values())
        return total_invitations / len(self.sessions_used)
    
    def get_most_used_session(self) -> Optional[str]:
        """Get the most used session ID.
        
        Returns:
            Optional[str]: Session ID with most invitations, or None if no sessions used.
        """
        if not self.invitations_per_session:
            return None
        
        return max(self.invitations_per_session.items(), key=lambda x: x[1])[0]
    
    def merge(self, other: 'InviteResult') -> 'InviteResult':
        """Merge with another InviteResult.
        
        Args:
            other: Another InviteResult to merge with.
            
        Returns:
            InviteResult: Merged InviteResult.
        """
        if not isinstance(other, InviteResult):
            raise TypeError("Can only merge with another InviteResult")
        
        # Combine sessions used (unique)
        combined_sessions = list(set(self.sessions_used + other.sessions_used))
        
        # Combine invitations per session
        combined_invitations = self.invitations_per_session.copy()
        for session_id, count in other.invitations_per_session.items():
            if session_id in combined_invitations:
                combined_invitations[session_id] += count
            else:
                combined_invitations[session_id] = count
        
        # Combine error messages
        combined_errors = self.error_messages + other.error_messages
        
        # Determine overall success
        combined_success = self.success and other.success
        
        return InviteResult(
            success=combined_success,
            invited=self.invited + other.invited,
            failed=self.failed + other.failed,
            skipped=self.skipped + other.skipped,
            sessions_used=combined_sessions,
            invitations_per_session=combined_invitations,
            error_messages=combined_errors,
            duration=self.duration + other.duration,
        )
    
    def __str__(self) -> str:
        """String representation of InviteResult.
        
        Returns:
            str: Formatted string representation.
        """
        if self.success:
            status = "✅ SUCCESS"
        else:
            status = "❌ FAILED"
        
        total_attempted = self.invited + self.failed
        success_rate = self.get_success_rate() * 100
        
        details = [
            f"Invited: {self.invited}",
            f"Failed: {self.failed}",
            f"Skipped: {self.skipped}",
            f"Success rate: {success_rate:.1f}%",
            f"Sessions used: {len(self.sessions_used)}",
            f"Duration: {self.duration:.2f}s",
        ]
        
        if self.error_messages:
            details.append(f"Errors: {len(self.error_messages)}")
        
        return f"{status} | " + " | ".join(details)