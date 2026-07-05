"""
Database model classes for SQLite data.
"""

import json
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Optional, Dict, Any, List


@dataclass
class SessionModel:
    """Session database model."""
    
    id: str
    encrypted_data: str
    phone_masked: str
    created_at: datetime
    last_used: Optional[datetime]
    invitations_today: int = 0
    is_active: bool = True
    health_score: float = 1.0
    max_daily_invitations: int = 50
    total_invitations: int = 0
    
    @classmethod
    def from_row(cls, row) -> 'SessionModel':
        """Create SessionModel from database row."""
        return cls(
            id=row['id'],
            encrypted_data=row['encrypted_data'],
            phone_masked=row['phone_masked'],
            created_at=datetime.fromisoformat(row['created_at']) if isinstance(row['created_at'], str) else row['created_at'],
            last_used=datetime.fromisoformat(row['last_used']) if row['last_used'] and isinstance(row['last_used'], str) else row['last_used'],
            invitations_today=row['invitations_today'],
            is_active=bool(row['is_active']),
            health_score=row['health_score'],
            max_daily_invitations=row.get('max_daily_invitations', 50),
            total_invitations=row.get('total_invitations', 0)
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)
    
    @property
    def can_be_used(self) -> bool:
        """Check if session can be used for invitations."""
        return (
            self.is_active and 
            self.health_score >= 0.5 and 
            self.invitations_today < self.max_daily_invitations
        )
    
    @property
    def invitations_remaining(self) -> int:
        """Get remaining invitations for today."""
        return max(0, self.max_daily_invitations - self.invitations_today)


@dataclass
class OperationModel:
    """Operation database model."""
    
    id: str
    user_id: int
    operation_type: str  # 'parse' or 'invite'
    status: str  # 'pending', 'running', 'completed', 'failed'
    parameters: str  # JSON string
    result: Optional[str]  # JSON string
    started_at: datetime
    completed_at: Optional[datetime]
    error_message: Optional[str]
    progress: float = 0.0
    total_items: int = 0
    completed_items: int = 0
    estimated_completion: Optional[datetime] = None
    
    @classmethod
    def from_row(cls, row) -> 'OperationModel':
        """Create OperationModel from database row."""
        return cls(
            id=row['id'],
            user_id=row['user_id'],
            operation_type=row['operation_type'],
            status=row['status'],
            parameters=row['parameters'],
            result=row['result'],
            started_at=datetime.fromisoformat(row['started_at']) if isinstance(row['started_at'], str) else row['started_at'],
            completed_at=datetime.fromisoformat(row['completed_at']) if row['completed_at'] and isinstance(row['completed_at'], str) else row['completed_at'],
            error_message=row['error_message'],
            progress=row.get('progress', 0.0),
            total_items=row.get('total_items', 0),
            completed_items=row.get('completed_items', 0),
            estimated_completion=datetime.fromisoformat(row['estimated_completion']) if row.get('estimated_completion') and isinstance(row.get('estimated_completion'), str) else row.get('estimated_completion')
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        # Parse JSON fields for easier access
        if self.parameters:
            data['parameters_parsed'] = json.loads(self.parameters)
        if self.result:
            data['result_parsed'] = json.loads(self.result)
        return data
    
    @property
    def duration(self) -> Optional[float]:
        """Get operation duration in seconds."""
        if self.completed_at and self.started_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None
    
    @property
    def is_completed(self) -> bool:
        """Check if operation is completed."""
        return self.status == 'completed'
    
    @property
    def is_failed(self) -> bool:
        """Check if operation failed."""
        return self.status == 'failed'
    
    @property
    def is_running(self) -> bool:
        """Check if operation is running."""
        return self.status == 'running'
    
    def update_progress(self, completed: int, total: int) -> None:
        """
        Update operation progress.
        
        Args:
            completed: Number of completed items
            total: Total number of items
        """
        self.completed_items = completed
        self.total_items = total
        if total > 0:
            self.progress = completed / total
        else:
            self.progress = 0.0


@dataclass
class UserStateModel:
    """User state database model."""
    
    user_id: int
    current_state: str
    state_data: Optional[str]  # JSON string
    last_interaction: datetime
    
    @classmethod
    def from_row(cls, row) -> 'UserStateModel':
        """Create UserStateModel from database row."""
        return cls(
            user_id=row['user_id'],
            current_state=row['current_state'],
            state_data=row['state_data'],
            last_interaction=datetime.fromisoformat(row['last_interaction']) if isinstance(row['last_interaction'], str) else row['last_interaction']
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = {
            'user_id': self.user_id,
            'current_state': self.current_state,
            'last_interaction': self.last_interaction
        }
        
        # Parse state data if present
        if self.state_data:
            data['state_data_parsed'] = json.loads(self.state_data)
            
        return data
    
    def get_state_data(self) -> Optional[Dict[str, Any]]:
        """Get parsed state data."""
        if self.state_data:
            return json.loads(self.state_data)
        return None
    
    def set_state_data(self, data: Dict[str, Any]) -> None:
        """Set state data as JSON string."""
        self.state_data = json.dumps(data)
    
    @property
    def is_stale(self, max_age_hours: int = 24) -> bool:
        """
        Check if state is stale.
        
        Args:
            max_age_hours: Maximum age in hours
            
        Returns:
            True if state is stale
        """
        age_hours = (datetime.now() - self.last_interaction).total_seconds() / 3600
        return age_hours > max_age_hours


@dataclass
class ErrorLogModel:
    """Error log database model."""
    
    id: Optional[int] = None
    error_type: str = ""
    error_message: str = ""
    context: Optional[str] = None  # JSON string
    user_id: Optional[int] = None
    operation_id: Optional[str] = None
    created_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    
    @classmethod
    def from_row(cls, row) -> 'ErrorLogModel':
        """Create ErrorLogModel from database row."""
        return cls(
            id=row['id'],
            error_type=row['error_type'],
            error_message=row['error_message'],
            context=row['context'],
            user_id=row['user_id'],
            operation_id=row['operation_id'],
            created_at=datetime.fromisoformat(row['created_at']) if isinstance(row['created_at'], str) else row['created_at'],
            resolved_at=datetime.fromisoformat(row['resolved_at']) if row['resolved_at'] and isinstance(row['resolved_at'], str) else row['resolved_at']
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data.pop('id', None)  # Remove ID for JSON serialization
        
        # Parse context if present
        if self.context:
            data['context_parsed'] = json.loads(self.context)
            
        return data
    
    def get_context(self) -> Optional[Dict[str, Any]]:
        """Get parsed context data."""
        if self.context:
            return json.loads(self.context)
        return None
    
    def set_context(self, context: Dict[str, Any]) -> None:
        """Set context as JSON string."""
        self.context = json.dumps(context)
    
    @property
    def is_resolved(self) -> bool:
        """Check if error is resolved."""
        return self.resolved_at is not None
    
    @property
    def age_seconds(self) -> Optional[float]:
        """Get error age in seconds."""
        if self.created_at:
            return (datetime.now() - self.created_at).total_seconds()
        return None