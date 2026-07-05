"""
TXT File Generator Module

Provides functionality for generating, reading, and validating TXT files
with user information for the Telegram Parser-Inviter Bot.
"""

import os
import re
from datetime import datetime
from typing import List, Dict, Tuple, Optional, Any, Set
from dataclasses import asdict
import logging

from src.models.user_info import UserInfo

# Configure logging
logger = logging.getLogger(__name__)


def generate_users_file(
    users: List[UserInfo], 
    source_chat: str, 
    output_path: str,
    batch_size: int = 1000
) -> str:
    """Generate a UTF-8 TXT file with user information.
    
    Args:
        users: List of UserInfo objects to write to file.
        source_chat: Source chat identifier or link for metadata.
        output_path: Path where to save the generated file.
        batch_size: Number of users to process in memory at once for large files.
        
    Returns:
        str: Absolute path to the generated file.
        
    Raises:
        ValueError: If users list is empty or output path is invalid.
        IOError: If file cannot be written.
    """
    if not users:
        raise ValueError("Cannot generate file: users list is empty")
    
    if not output_path:
        raise ValueError("Output path cannot be empty")
    
    # Ensure output directory exists
    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
    
    # Calculate statistics
    stats = calculate_stats(users)
    
    # Generate metadata header
    metadata = generate_metadata(source_chat, stats)
    
    # Write file with batch processing for large files
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            # Write metadata header
            f.write(metadata)
            f.write('\n\n')
            
            # Process users in batches for memory efficiency
            total_users = len(users)
            for i in range(0, total_users, batch_size):
                batch = users[i:i + batch_size]
                
                # Format and write each user
                for user in batch:
                    user_line = format_user_line(user)
                    f.write(user_line + '\n')
                
                # Log progress for large files
                if total_users > 1000 and (i + batch_size) % 1000 == 0:
                    logger.info(f"Processed {min(i + batch_size, total_users)}/{total_users} users")
        
        logger.info(f"Generated file {output_path} with {len(users)} users")
        return os.path.abspath(output_path)
        
    except IOError as e:
        logger.error(f"Failed to write file {output_path}: {e}")
        raise IOError(f"Failed to write file: {e}")


def read_users_file(file_path: str) -> List[UserInfo]:
    """Read user information from a TXT file.
    
    Args:
        file_path: Path to the TXT file to read.
        
    Returns:
        List[UserInfo]: List of UserInfo objects parsed from file.
        
    Raises:
        FileNotFoundError: If file doesn't exist.
        ValueError: If file format is invalid.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")
    
    users = []
    user_ids_seen: Set[int] = set()
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        # Skip metadata header lines (lines starting with #)
        # and empty lines after header
        skip_header = True
        for line in lines:
            line = line.strip()
            
            # Skip empty lines
            if not line:
                continue
            
            # Skip metadata lines
            if line.startswith('#'):
                continue
            
            # Process user lines
            user = parse_user_line(line)
            if user:
                # Skip duplicates within the same file
                if user.user_id not in user_ids_seen:
                    user_ids_seen.add(user.user_id)
                    users.append(user)
        
        logger.info(f"Read {len(users)} users from {file_path}")
        return users
        
    except UnicodeDecodeError:
        raise ValueError("File is not UTF-8 encoded")
    except Exception as e:
        logger.error(f"Failed to read file {file_path}: {e}")
        raise ValueError(f"Invalid file format: {e}")


def validate_file_format(file_path: str) -> bool:
    """Validate the format of a TXT file.
    
    Checks:
    1. File exists and is readable
    2. File is UTF-8 encoded
    3. Contains valid metadata header (optional)
    4. User lines follow expected format
    
    Args:
        file_path: Path to the TXT file to validate.
        
    Returns:
        bool: True if file format is valid, False otherwise.
    """
    if not os.path.exists(file_path):
        logger.warning(f"File not found: {file_path}")
        return False
    
    try:
        # Try to read the file
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check if file has content
        if not content.strip():
            logger.warning("File is empty")
            return False
        
        lines = content.split('\n')
        
        # Check for metadata header (optional but recommended)
        has_metadata = any(line.startswith('# Source: ') for line in lines[:10])
        
        # Check user lines
        valid_user_lines = 0
        for line in lines:
            line = line.strip()
            
            # Skip empty lines and metadata
            if not line or line.startswith('#'):
                continue
            
            # Try to parse as user line
            if parse_user_line(line):
                valid_user_lines += 1
        
        # At least one valid user line should be present
        if valid_user_lines == 0:
            logger.warning("No valid user lines found in file")
            return False
        
        logger.debug(f"File validation passed: {valid_user_lines} user lines")
        return True
        
    except UnicodeDecodeError:
        logger.warning("File is not UTF-8 encoded")
        return False
    except Exception as e:
        logger.error(f"File validation failed: {e}")
        return False


def format_user_line(user: UserInfo) -> str:
    """Format a UserInfo object as a TXT file line.
    
    Format examples:
        - @username
        - 123456789  # user_id (no username available)
        - @username  # cannot_add - user privacy settings
    
    Args:
        user: UserInfo object to format.
        
    Returns:
        str: Formatted line for TXT file.
    """
    if user.username:
        line = f"@{user.username}  # id:{user.user_id}"
    else:
        line = str(user.user_id)
        line += "  # user_id (без username)"
    
    # Add comment for users that cannot be added
    if not user.can_be_added:
        if '#' in line:
            line += " - cannot_add - настройки приватности пользователя"
        else:
            line += "  # cannot_add - настройки приватности пользователя"
    
    return line


def parse_user_line(line: str) -> Optional[UserInfo]:
    """Parse a TXT file line into a UserInfo object.
    
    Args:
        line: Line from TXT file to parse.
        
    Returns:
        Optional[UserInfo]: Parsed UserInfo object, or None if line cannot be parsed.
    """
    # Remove trailing comment if present
    line = line.strip()
    comment = ""
    if '#' in line:
        parts = line.split('#', 1)
        line = parts[0].strip()
        comment = parts[1].strip().lower()
    
    can_be_added = "cannot_add" not in comment
    
    if not line:
        return None
    
    # Check if line starts with @ (username)
    if line.startswith('@'):
        username = line[1:].strip()
        user_id = None
        id_match = re.search(r'id:(\d+)', comment)
        if id_match:
            user_id = int(id_match.group(1))
        else:
            user_id = abs(hash(username)) % 1000000000
        return UserInfo(
            user_id=user_id,
            username=username,
            first_name=None,
            last_name=None,
            can_be_added=can_be_added,
        )
    
    # Check if line is a user ID (numeric)
    elif line.isdigit():
        user_id = int(line)
        return UserInfo(
            user_id=user_id,
            username=None,
            first_name=None,
            last_name=None,
            can_be_added=can_be_added,
        )
    
    # Try to match patterns like "123456789  # something"
    match = re.match(r'^(\d+)\s*(?:#.*)?$', line)
    if match:
        user_id = int(match.group(1))
        return UserInfo(
            user_id=user_id,
            username=None,
            first_name=None,
            last_name=None,
            can_be_added=can_be_added,
        )
    
    # Try to match username patterns with cannot_add
    match = re.match(r'^@([a-zA-Z0-9_]+)\s*(?:#.*)?$', line, re.IGNORECASE)
    if match:
        username = match.group(1)
        id_match = re.search(r'id:(\d+)', comment)
        user_id = int(id_match.group(1)) if id_match else abs(hash(username)) % 1000000000
        return UserInfo(
            user_id=user_id,
            username=username,
            first_name=None,
            last_name=None,
            can_be_added=can_be_added,
        )
    
    return None


def generate_metadata(source_chat: str, stats: Dict[str, Any]) -> str:
    """Generate metadata header for TXT file.
    
    Args:
        source_chat: Source chat identifier or link.
        stats: Statistics dictionary from calculate_stats().
        
    Returns:
        str: Formatted metadata header.
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    metadata_lines = [
        f"# Source: {source_chat}",
        f"# Parsed: {timestamp}",
        f"# Total Users: {stats.get('total_users', 0)}",
        f"# Unique Users: {stats.get('unique_users', 0)}",
        f"# Duplicates Skipped: {stats.get('duplicates_skipped', 0)}",
    ]
    
    # Add additional statistics if available
    if stats.get('cannot_add_count', 0) > 0:
        metadata_lines.append(f"# Cannot Add: {stats.get('cannot_add_count', 0)}")
    
    if stats.get('bot_count', 0) > 0:
        metadata_lines.append(f"# Bots: {stats.get('bot_count', 0)}")
    
    return '\n'.join(metadata_lines)


def calculate_stats(users: List[UserInfo]) -> Dict[str, Any]:
    """Calculate statistics for a list of users.
    
    Args:
        users: List of UserInfo objects.
        
    Returns:
        Dict[str, Any]: Dictionary with statistics.
    """
    if not users:
        return {
            'total_users': 0,
            'unique_users': 0,
            'duplicates_skipped': 0,
            'cannot_add_count': 0,
            'bot_count': 0,
        }
    
    # Count unique users based on user_id
    unique_user_ids: Set[int] = set()
    cannot_add_count = 0
    bot_count = 0
    
    for user in users:
        unique_user_ids.add(user.user_id)
        if not user.can_be_added:
            cannot_add_count += 1
        if user.is_bot:
            bot_count += 1
    
    total_users = len(users)
    unique_users = len(unique_user_ids)
    duplicates_skipped = total_users - unique_users
    
    return {
        'total_users': total_users,
        'unique_users': unique_users,
        'duplicates_skipped': duplicates_skipped,
        'cannot_add_count': cannot_add_count,
        'bot_count': bot_count,
    }


def parse_metadata(content: str) -> Dict[str, Any]:
    """Parse metadata from file content.
    
    Args:
        content: File content as string.
        
    Returns:
        Dict[str, Any]: Dictionary with parsed metadata.
    """
    metadata = {}
    lines = content.split('\n')
    
    for line in lines[:20]:  # Check first 20 lines for metadata
        line = line.strip()
        if not line.startswith('#'):
            continue
        
        # Remove comment symbol and split by colon
        line = line[1:].strip()
        if ':' in line:
            key, value = line.split(':', 1)
            key = key.strip()
            value = value.strip()
            
            # Parse numeric values
            if key in ['Total Users', 'Unique Users', 'Duplicates Skipped', 'Cannot Add', 'Bots']:
                try:
                    value = int(value)
                except ValueError:
                    pass
            
            metadata[key] = value
    
    return metadata


def split_large_file(input_path: str, output_dir: str, max_users_per_file: int = 5000) -> List[str]:
    """Split a large TXT file into multiple smaller files.
    
    Args:
        input_path: Path to the large input file.
        output_dir: Directory where to save split files.
        max_users_per_file: Maximum number of users per output file.
        
    Returns:
        List[str]: List of paths to created files.
        
    Raises:
        FileNotFoundError: If input file doesn't exist.
        ValueError: If input file format is invalid.
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Input file not found: {input_path}")
    
    # Read all users from input file
    all_users = read_users_file(input_path)
    
    if not all_users:
        return []
    
    # Create output directory if it doesn't exist
    os.makedirs(output_dir, exist_ok=True)
    
    # Split users into chunks
    file_paths = []
    base_name = os.path.splitext(os.path.basename(input_path))[0]
    
    for i in range(0, len(all_users), max_users_per_file):
        chunk = all_users[i:i + max_users_per_file]
        chunk_num = i // max_users_per_file + 1
        
        # Generate output filename
        output_filename = f"{base_name}_part{chunk_num:03d}.txt"
        output_path = os.path.join(output_dir, output_filename)
        
        # Generate file with modified source chat in metadata
        source_chat = f"{base_name} (part {chunk_num})"
        generate_users_file(chunk, source_chat, output_path)
        
        file_paths.append(output_path)
        logger.info(f"Created file {output_path} with {len(chunk)} users")
    
    return file_paths


def merge_files(file_paths: List[str], output_path: str) -> str:
    """Merge multiple TXT files into one.
    
    Args:
        file_paths: List of paths to TXT files to merge.
        output_path: Path where to save merged file.
        
    Returns:
        str: Path to merged file.
        
    Raises:
        ValueError: If no valid files provided.
        FileNotFoundError: If any input file doesn't exist.
    """
    if not file_paths:
        raise ValueError("No files to merge")
    
    all_users = []
    unique_user_ids: Set[int] = set()
    
    for file_path in file_paths:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")
        
        users = read_users_file(file_path)
        for user in users:
            if user.user_id not in unique_user_ids:
                unique_user_ids.add(user.user_id)
                all_users.append(user)
    
    if not all_users:
        raise ValueError("No valid users found in input files")
    
    # Generate merged file
    source_chat = "merged from multiple sources"
    return generate_users_file(all_users, source_chat, output_path)