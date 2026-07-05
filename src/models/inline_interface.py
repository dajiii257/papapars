"""
Inline Interface Model

Represents inline button menus and buttons for Telegram interface.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import uuid
import json


@dataclass
class InlineButton:
    """Represents an inline button."""
    
    text: str
    callback_data: str
    url: Optional[str] = None
    
    # Visual styling
    emoji: Optional[str] = None
    color: str = "default"  # "default", "primary", "danger", "success"
    
    # Behavior
    requires_confirmation: bool = False
    confirmation_text: Optional[str] = None
    
    def validate(self) -> Dict[str, str]:
        """Validate the InlineButton instance.
        
        Returns:
            Dict[str, str]: Dictionary of validation errors, empty if valid.
        """
        errors = {}
        
        # Validate text
        if not isinstance(self.text, str):
            errors['text'] = "Button text must be a string"
        elif not self.text.strip():
            errors['text'] = "Button text cannot be empty"
        elif len(self.text) > 64:
            errors['text'] = "Button text cannot exceed 64 characters"
        
        # Validate callback_data
        if not isinstance(self.callback_data, str):
            errors['callback_data'] = "Callback data must be a string"
        elif not self.callback_data.strip():
            errors['callback_data'] = "Callback data cannot be empty"
        elif len(self.callback_data) > 64:
            errors['callback_data'] = "Callback data cannot exceed 64 bytes"
        
        # Validate url if present
        if self.url is not None:
            if not isinstance(self.url, str):
                errors['url'] = "URL must be a string"
            elif not self.url.startswith(('http://', 'https://')):
                errors['url'] = "URL must start with http:// or https://"
            elif len(self.url) > 200:
                errors['url'] = "URL cannot exceed 200 characters"
        
        # Validate emoji if present
        if self.emoji is not None:
            if not isinstance(self.emoji, str):
                errors['emoji'] = "Emoji must be a string"
            elif len(self.emoji) > 2:  # Most emojis are 1-2 characters
                errors['emoji'] = "Emoji cannot exceed 2 characters"
        
        # Validate color
        valid_colors = {"default", "primary", "danger", "success"}
        if self.color not in valid_colors:
            errors['color'] = f"Invalid color. Must be one of: {valid_colors}"
        
        # Validate requires_confirmation
        if not isinstance(self.requires_confirmation, bool):
            errors['requires_confirmation'] = "requires_confirmation must be a boolean"
        
        # Validate confirmation_text if requires_confirmation is True
        if self.requires_confirmation and self.confirmation_text is None:
            errors['confirmation_text'] = "Confirmation text is required when requires_confirmation is True"
        
        if self.confirmation_text is not None:
            if not isinstance(self.confirmation_text, str):
                errors['confirmation_text'] = "Confirmation text must be a string"
            elif not self.confirmation_text.strip():
                errors['confirmation_text'] = "Confirmation text cannot be empty"
            elif len(self.confirmation_text) > 128:
                errors['confirmation_text'] = "Confirmation text cannot exceed 128 characters"
        
        return errors
    
    def is_valid(self) -> bool:
        """Check if the InlineButton instance is valid.
        
        Returns:
            bool: True if valid, False otherwise.
        """
        return not bool(self.validate())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert InlineButton instance to dictionary for serialization.
        
        Returns:
            Dict[str, Any]: Dictionary representation.
        """
        result = {
            'text': self.text,
            'callback_data': self.callback_data,
            'url': self.url,
            'emoji': self.emoji,
            'color': self.color,
            'requires_confirmation': self.requires_confirmation,
            'confirmation_text': self.confirmation_text,
        }
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'InlineButton':
        """Create InlineButton instance from dictionary.
        
        Args:
            data: Dictionary representation of InlineButton.
            
        Returns:
            InlineButton: Instance created from dictionary.
        """
        return cls(
            text=data['text'],
            callback_data=data['callback_data'],
            url=data.get('url'),
            emoji=data.get('emoji'),
            color=data.get('color', 'default'),
            requires_confirmation=data.get('requires_confirmation', False),
            confirmation_text=data.get('confirmation_text'),
        )
    
    def get_display_text(self) -> str:
        """Get the display text with emoji if available.
        
        Returns:
            str: Display text with emoji.
        """
        if self.emoji:
            return f"{self.emoji} {self.text}"
        return self.text
    
    def get_telegram_button(self) -> Dict[str, Any]:
        """Convert to Telegram inline button format.
        
        Returns:
            Dict[str, Any]: Telegram inline button dictionary.
        """
        button = {
            'text': self.get_display_text(),
            'callback_data': self.callback_data,
        }
        
        if self.url:
            button['url'] = self.url
        
        return button


@dataclass
class InlineMenu:
    """Represents an inline button menu state."""
    
    menu_id: str
    title: str
    description: str
    
    # Button configuration
    buttons: List[InlineButton]
    layout: List[int]  # buttons per row
    
    # Navigation
    parent_menu: Optional[str]
    back_button: bool = True
    
    # State management
    data: Dict[str, Any] = field(default_factory=dict)
    expires_at: Optional[datetime] = None
    
    def validate(self) -> Dict[str, str]:
        """Validate the InlineMenu instance.
        
        Returns:
            Dict[str, str]: Dictionary of validation errors, empty if valid.
        """
        errors = {}
        
        # Validate menu_id
        if not isinstance(self.menu_id, str):
            errors['menu_id'] = "Menu ID must be a string"
        elif not self.menu_id.strip():
            errors['menu_id'] = "Menu ID cannot be empty"
        
        # Validate title
        if not isinstance(self.title, str):
            errors['title'] = "Title must be a string"
        elif not self.title.strip():
            errors['title'] = "Title cannot be empty"
        elif len(self.title) > 256:
            errors['title'] = "Title cannot exceed 256 characters"
        
        # Validate description
        if not isinstance(self.description, str):
            errors['description'] = "Description must be a string"
        elif len(self.description) > 1024:
            errors['description'] = "Description cannot exceed 1024 characters"
        
        # Validate buttons
        if not isinstance(self.buttons, list):
            errors['buttons'] = "Buttons must be a list"
        elif not self.buttons:
            errors['buttons'] = "Menu must have at least one button"
        else:
            for i, button in enumerate(self.buttons):
                if not isinstance(button, InlineButton):
                    errors[f'buttons[{i}]'] = "Button must be an InlineButton instance"
                    break
                button_errors = button.validate()
                if button_errors:
                    errors[f'buttons[{i}]'] = f"Button validation failed: {button_errors}"
                    break
        
        # Validate layout
        if not isinstance(self.layout, list):
            errors['layout'] = "Layout must be a list"
        elif not self.layout:
            errors['layout'] = "Layout cannot be empty"
        else:
            total_buttons = len(self.buttons)
            layout_sum = sum(self.layout)
            
            if layout_sum != total_buttons:
                errors['layout'] = f"Layout sum ({layout_sum}) must equal total buttons ({total_buttons})"
            
            for i, count in enumerate(self.layout):
                if not isinstance(count, int):
                    errors[f'layout[{i}]'] = "Layout count must be an integer"
                    break
                if count <= 0:
                    errors[f'layout[{i}]'] = "Layout count must be positive"
                    break
        
        # Validate parent_menu if present
        if self.parent_menu is not None:
            if not isinstance(self.parent_menu, str):
                errors['parent_menu'] = "Parent menu ID must be a string"
            elif not self.parent_menu.strip():
                errors['parent_menu'] = "Parent menu ID cannot be empty"
        
        # Validate back_button
        if not isinstance(self.back_button, bool):
            errors['back_button'] = "back_button must be a boolean"
        
        # Validate data
        if not isinstance(self.data, dict):
            errors['data'] = "Data must be a dictionary"
        
        # Validate expires_at if present
        if self.expires_at is not None:
            if not isinstance(self.expires_at, datetime):
                errors['expires_at'] = "Expires at must be a datetime"
        
        return errors
    
    def is_valid(self) -> bool:
        """Check if the InlineMenu instance is valid.
        
        Returns:
            bool: True if valid, False otherwise.
        """
        return not bool(self.validate())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert InlineMenu instance to dictionary for serialization.
        
        Returns:
            Dict[str, Any]: Dictionary representation.
        """
        result = {
            'menu_id': self.menu_id,
            'title': self.title,
            'description': self.description,
            'buttons': [button.to_dict() for button in self.buttons],
            'layout': self.layout,
            'parent_menu': self.parent_menu,
            'back_button': self.back_button,
            'data': self.data,
        }
        
        if self.expires_at:
            result['expires_at'] = self.expires_at.isoformat()
        
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'InlineMenu':
        """Create InlineMenu instance from dictionary.
        
        Args:
            data: Dictionary representation of InlineMenu.
            
        Returns:
            InlineMenu: Instance created from dictionary.
        """
        # Handle datetime field
        expires_at = data.get('expires_at')
        if isinstance(expires_at, str):
            expires_at = datetime.fromisoformat(expires_at)
        
        # Convert button dictionaries to InlineButton instances
        buttons = [InlineButton.from_dict(btn_data) for btn_data in data['buttons']]
        
        return cls(
            menu_id=data['menu_id'],
            title=data['title'],
            description=data['description'],
            buttons=buttons,
            layout=data['layout'],
            parent_menu=data.get('parent_menu'),
            back_button=data.get('back_button', True),
            data=data.get('data', {}),
            expires_at=expires_at,
        )
    
    @classmethod
    def create_new(
        cls,
        title: str,
        description: str,
        buttons: List[InlineButton],
        layout: List[int],
        parent_menu: Optional[str] = None,
        back_button: bool = True,
        data: Optional[Dict[str, Any]] = None,
        ttl_minutes: int = 30
    ) -> 'InlineMenu':
        """Create a new inline menu instance.
        
        Args:
            title: Menu title.
            description: Menu description.
            buttons: List of buttons.
            layout: Button layout (buttons per row).
            parent_menu: Parent menu ID (optional).
            back_button: Whether to show back button.
            data: Additional data (optional).
            ttl_minutes: Time to live in minutes.
            
        Returns:
            InlineMenu: New inline menu instance.
        """
        if data is None:
            data = {}
        
        return cls(
            menu_id=str(uuid.uuid4()),
            title=title,
            description=description,
            buttons=buttons,
            layout=layout,
            parent_menu=parent_menu,
            back_button=back_button,
            data=data,
            expires_at=datetime.now() + timedelta(minutes=ttl_minutes),
        )
    
    def add_button(self, button: InlineButton, row: Optional[int] = None) -> None:
        """Add a button to the menu.
        
        Args:
            button: Button to add.
            row: Row index to add button to (optional).
        """
        if row is None:
            # Add to last row
            self.buttons.append(button)
            if self.layout:
                self.layout[-1] += 1
            else:
                self.layout.append(1)
        else:
            # Insert at specific row
            if row < 0 or row >= len(self.layout):
                raise IndexError(f"Row index {row} out of bounds")
            
            # Calculate position in buttons list
            position = sum(self.layout[:row])
            self.buttons.insert(position, button)
            self.layout[row] += 1
    
    def get_button(self, callback_data: str) -> Optional[InlineButton]:
        """Get button by callback data.
        
        Args:
            callback_data: Callback data to search for.
            
        Returns:
            Optional[InlineButton]: Button if found, None otherwise.
        """
        for button in self.buttons:
            if button.callback_data == callback_data:
                return button
        return None
    
    def get_telegram_keyboard(self) -> List[List[Dict[str, Any]]]:
        """Convert to Telegram inline keyboard format.
        
        Returns:
            List[List[Dict[str, Any]]]: Telegram inline keyboard.
        """
        keyboard = []
        button_index = 0
        
        for row_size in self.layout:
            row = []
            for _ in range(row_size):
                if button_index < len(self.buttons):
                    row.append(self.buttons[button_index].get_telegram_button())
                    button_index += 1
            if row:
                keyboard.append(row)
        
        # Add back button if needed
        if self.back_button and self.parent_menu:
            back_button = InlineButton(
                text="⬅️ Back",
                callback_data=f"menu:{self.parent_menu}",
                emoji="⬅️",
                color="default"
            )
            keyboard.append([back_button.get_telegram_button()])
        
        return keyboard
    
    def is_expired(self) -> bool:
        """Check if menu is expired.
        
        Returns:
            bool: True if expired, False otherwise.
        """
        if self.expires_at is None:
            return False
        return datetime.now() > self.expires_at
    
    def get_remaining_time(self) -> Optional[timedelta]:
        """Get remaining time before expiration.
        
        Returns:
            Optional[timedelta]: Remaining time if expires_at is set, None otherwise.
        """
        if self.expires_at is None:
            return None
        return self.expires_at - datetime.now()
    
    def get_message_text(self) -> str:
        """Get formatted message text for the menu.
        
        Returns:
            str: Formatted message text.
        """
        lines = [f"**{self.title}**", "", self.description]
        
        if self.data:
            lines.append("")
            for key, value in self.data.items():
                if isinstance(value, (str, int, float, bool)):
                    lines.append(f"• **{key}**: {value}")
        
        return "\n".join(lines)
    
    def __str__(self) -> str:
        """String representation of InlineMenu.
        
        Returns:
            str: Formatted string representation.
        """
        button_count = len(self.buttons)
        row_count = len(self.layout)
        
        summary = [
            f"Menu {self.menu_id[:8]}...",
            f'"{self.title}"',
            f"Buttons: {button_count}",
            f"Rows: {row_count}",
        ]
        
        if self.parent_menu:
            summary.append(f"Parent: {self.parent_menu[:8]}...")
        
        if self.expires_at:
            remaining = self.get_remaining_time()
            if remaining:
                summary.append(f"Expires in: {remaining}")
        
        return " | ".join(summary)