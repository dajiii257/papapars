"""
Operation State Model

Tracks the state of a long-running operation with progress and checkpointing.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import uuid
import json


@dataclass
class OperationState:
    """Tracks the state of a long-running operation."""
    
    operation_id: str
    user_id: int
    operation_type: str  # 'parse_members', 'parse_messages', 'invite'
    
    # Progress tracking
    status: str  # 'initializing', 'running', 'paused', 'completed', 'failed'
    progress: float  # 0.0 to 1.0
    current_item: int
    total_items: int
    started_at: datetime
    
    # Results
    successful_items: List[Any] = field(default_factory=list)
    failed_items: List[Dict[str, Any]] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    
    # Performance metrics
    items_per_second: float = 0.0
    estimated_completion: Optional[datetime] = None
    
    # Recovery information
    checkpoint_data: Optional[Dict[str, Any]] = None
    can_resume: bool = False
    
    def validate(self) -> Dict[str, str]:
        """Validate the OperationState instance.
        
        Returns:
            Dict[str, str]: Dictionary of validation errors, empty if valid.
        """
        errors = {}
        
        # Validate operation_id
        if not isinstance(self.operation_id, str):
            errors['operation_id'] = "Operation ID must be a string"
        elif not self.operation_id.strip():
            errors['operation_id'] = "Operation ID cannot be empty"
        
        # Validate user_id
        if not isinstance(self.user_id, int):
            errors['user_id'] = "User ID must be an integer"
        elif self.user_id <= 0:
            errors['user_id'] = "User ID must be positive"
        
        # Validate operation_type
        valid_operation_types = {'parse_members', 'parse_messages', 'invite'}
        if self.operation_type not in valid_operation_types:
            errors['operation_type'] = f"Invalid operation type. Must be one of: {valid_operation_types}"
        
        # Validate status
        valid_statuses = {'initializing', 'running', 'paused', 'completed', 'failed'}
        if self.status not in valid_statuses:
            errors['status'] = f"Invalid status. Must be one of: {valid_statuses}"
        
        # Validate progress
        if not isinstance(self.progress, float):
            errors['progress'] = "Progress must be a float"
        elif self.progress < 0.0 or self.progress > 1.0:
            errors['progress'] = "Progress must be between 0.0 and 1.0"
        
        # Validate current_item
        if not isinstance(self.current_item, int):
            errors['current_item'] = "Current item must be an integer"
        elif self.current_item < 0:
            errors['current_item'] = "Current item cannot be negative"
        
        # Validate total_items
        if not isinstance(self.total_items, int):
            errors['total_items'] = "Total items must be an integer"
        elif self.total_items < 0:
            errors['total_items'] = "Total items cannot be negative"
        elif self.current_item > self.total_items:
            errors['current_item'] = "Current item cannot exceed total items"
        
        # Validate started_at
        if not isinstance(self.started_at, datetime):
            errors['started_at'] = "Started at must be a datetime"
        
        # Validate successful_items
        if not isinstance(self.successful_items, list):
            errors['successful_items'] = "Successful items must be a list"
        
        # Validate failed_items
        if not isinstance(self.failed_items, list):
            errors['failed_items'] = "Failed items must be a list"
        else:
            for i, item in enumerate(self.failed_items):
                if not isinstance(item, dict):
                    errors[f'failed_items[{i}]'] = "Failed item must be a dictionary"
                    break
        
        # Validate warnings
        if not isinstance(self.warnings, list):
            errors['warnings'] = "Warnings must be a list"
        else:
            for i, warning in enumerate(self.warnings):
                if not isinstance(warning, str):
                    errors[f'warnings[{i}]'] = "Warning must be a string"
                    break
        
        # Validate items_per_second
        if not isinstance(self.items_per_second, float):
            errors['items_per_second'] = "Items per second must be a float"
        elif self.items_per_second < 0.0:
            errors['items_per_second'] = "Items per second cannot be negative"
        
        # Validate estimated_completion if present
        if self.estimated_completion is not None:
            if not isinstance(self.estimated_completion, datetime):
                errors['estimated_completion'] = "Estimated completion must be a datetime"
        
        # Validate checkpoint_data if present
        if self.checkpoint_data is not None:
            if not isinstance(self.checkpoint_data, dict):
                errors['checkpoint_data'] = "Checkpoint data must be a dictionary"
        
        # Validate can_resume
        if not isinstance(self.can_resume, bool):
            errors['can_resume'] = "can_resume must be a boolean"
        
        return errors
    
    def is_valid(self) -> bool:
        """Check if the OperationState instance is valid.
        
        Returns:
            bool: True if valid, False otherwise.
        """
        return not bool(self.validate())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert OperationState instance to dictionary for serialization.
        
        Returns:
            Dict[str, Any]: Dictionary representation.
        """
        result = {
            'operation_id': self.operation_id,
            'user_id': self.user_id,
            'operation_type': self.operation_type,
            'status': self.status,
            'progress': self.progress,
            'current_item': self.current_item,
            'total_items': self.total_items,
            'started_at': self.started_at.isoformat(),
            'successful_items': self.successful_items,
            'failed_items': self.failed_items,
            'warnings': self.warnings,
            'items_per_second': self.items_per_second,
            'can_resume': self.can_resume,
        }
        
        if self.estimated_completion:
            result['estimated_completion'] = self.estimated_completion.isoformat()
        
        if self.checkpoint_data:
            result['checkpoint_data'] = self.checkpoint_data
        
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'OperationState':
        """Create OperationState instance from dictionary.
        
        Args:
            data: Dictionary representation of OperationState.
            
        Returns:
            OperationState: Instance created from dictionary.
        """
        # Handle datetime fields
        started_at = data.get('started_at')
        estimated_completion = data.get('estimated_completion')
        
        if isinstance(started_at, str):
            started_at = datetime.fromisoformat(started_at)
        if isinstance(estimated_completion, str):
            estimated_completion = datetime.fromisoformat(estimated_completion)
        
        return cls(
            operation_id=data['operation_id'],
            user_id=data['user_id'],
            operation_type=data['operation_type'],
            status=data['status'],
            progress=data['progress'],
            current_item=data['current_item'],
            total_items=data['total_items'],
            started_at=started_at,
            successful_items=data.get('successful_items', []),
            failed_items=data.get('failed_items', []),
            warnings=data.get('warnings', []),
            items_per_second=data.get('items_per_second', 0.0),
            estimated_completion=estimated_completion,
            checkpoint_data=data.get('checkpoint_data'),
            can_resume=data.get('can_resume', False),
        )
    
    @classmethod
    def create_new(
        cls,
        user_id: int,
        operation_type: str,
        total_items: int = 0
    ) -> 'OperationState':
        """Create a new operation state instance.
        
        Args:
            user_id: The user ID initiating the operation.
            operation_type: Type of operation.
            total_items: Total number of items to process.
            
        Returns:
            OperationState: New operation state instance.
        """
        return cls(
            operation_id=str(uuid.uuid4()),
            user_id=user_id,
            operation_type=operation_type,
            status='initializing',
            progress=0.0,
            current_item=0,
            total_items=total_items,
            started_at=datetime.now(),
            successful_items=[],
            failed_items=[],
            warnings=[],
            items_per_second=0.0,
            estimated_completion=None,
            checkpoint_data=None,
            can_resume=False,
        )
    
    def update_progress(
        self,
        current_item: int,
        successful: Optional[Any] = None,
        failed: Optional[Dict[str, Any]] = None,
        warning: Optional[str] = None
    ) -> None:
        """Update operation progress.
        
        Args:
            current_item: Current item being processed.
            successful: Successful item to add (optional).
            failed: Failed item details (optional).
            warning: Warning message (optional).
        """
        if self.total_items > 0:
            self.progress = min(1.0, current_item / self.total_items)
        else:
            self.progress = 0.0
        
        self.current_item = current_item
        
        if successful is not None:
            self.successful_items.append(successful)
        
        if failed is not None:
            self.failed_items.append(failed)
        
        if warning is not None:
            self.warnings.append(warning)
        
        # Update performance metrics
        elapsed = (datetime.now() - self.started_at).total_seconds()
        if elapsed > 0:
            self.items_per_second = current_item / elapsed
        
        # Update estimated completion
        if self.items_per_second > 0 and self.total_items > 0:
            remaining_items = self.total_items - current_item
            remaining_seconds = remaining_items / self.items_per_second
            self.estimated_completion = datetime.now() + timedelta(seconds=remaining_seconds)
    
    def mark_running(self) -> None:
        """Mark operation as running."""
        self.status = 'running'
    
    def mark_paused(self) -> None:
        """Mark operation as paused."""
        self.status = 'paused'
        self.can_resume = True
    
    def mark_completed(self) -> None:
        """Mark operation as completed."""
        self.status = 'completed'
        self.progress = 1.0
        self.current_item = self.total_items
        self.can_resume = False
    
    def mark_failed(self, error_message: str) -> None:
        """Mark operation as failed.
        
        Args:
            error_message: Error message describing the failure.
        """
        self.status = 'failed'
        self.can_resume = True
        if error_message not in self.warnings:
            self.warnings.append(f"Operation failed: {error_message}")
    
    def save_checkpoint(self, data: Dict[str, Any]) -> None:
        """Save checkpoint data for recovery.
        
        Args:
            data: Checkpoint data to save.
        """
        self.checkpoint_data = data
        self.can_resume = True
    
    def get_checkpoint(self) -> Optional[Dict[str, Any]]:
        """Get checkpoint data for recovery.
        
        Returns:
            Optional[Dict[str, Any]]: Checkpoint data if available, None otherwise.
        """
        return self.checkpoint_data
    
    def clear_checkpoint(self) -> None:
        """Clear checkpoint data."""
        self.checkpoint_data = None
    
    def get_summary(self) -> Dict[str, Any]:
        """Get operation summary.
        
        Returns:
            Dict[str, Any]: Operation summary.
        """
        return {
            'operation_id': self.operation_id,
            'operation_type': self.operation_type,
            'status': self.status,
            'progress_percent': int(self.progress * 100),
            'processed': self.current_item,
            'total': self.total_items,
            'successful': len(self.successful_items),
            'failed': len(self.failed_items),
            'warnings': len(self.warnings),
            'items_per_second': round(self.items_per_second, 2),
            'elapsed_seconds': round((datetime.now() - self.started_at).total_seconds(), 2),
            'can_resume': self.can_resume,
        }
    
    def is_completed(self) -> bool:
        """Check if operation is completed.
        
        Returns:
            bool: True if completed, False otherwise.
        """
        return self.status == 'completed'
    
    def is_failed(self) -> bool:
        """Check if operation is failed.
        
        Returns:
            bool: True if failed, False otherwise.
        """
        return self.status == 'failed'
    
    def is_running(self) -> bool:
        """Check if operation is running.
        
        Returns:
            bool: True if running, False otherwise.
        """
        return self.status == 'running'
    
    def __str__(self) -> str:
        """String representation of OperationState.
        
        Returns:
            str: Formatted string representation.
        """
        progress_percent = int(self.progress * 100)
        elapsed = datetime.now() - self.started_at
        elapsed_str = str(elapsed).split('.')[0]  # Remove microseconds
        
        summary = [
            f"Operation {self.operation_id[:8]}...",
            f"[{self.status.upper()}]",
            f"Type: {self.operation_type}",
            f"Progress: {progress_percent}%",
            f"Items: {self.current_item}/{self.total_items}",
            f"Elapsed: {elapsed_str}",
        ]
        
        if self.estimated_completion:
            time_left = self.estimated_completion - datetime.now()
            if time_left.total_seconds() > 0:
                time_left_str = str(time_left).split('.')[0]
                summary.append(f"ETA: {time_left_str}")
        
        return " | ".join(summary)