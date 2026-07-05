"""
File Handler Component

This module provides functionality for TXT file generation and processing
for the Telegram Parser-Inviter Bot. It handles UTF-8 encoding, metadata
inclusion, and large file operations.
"""

from .txt_generator import (
    generate_users_file,
    read_users_file,
    validate_file_format,
    format_user_line,
    parse_metadata,
    calculate_stats,
)

__all__ = [
    'generate_users_file',
    'read_users_file',
    'validate_file_format',
    'format_user_line',
    'parse_metadata',
    'calculate_stats',
]


from .handler import FileHandler

__all__.append('FileHandler')