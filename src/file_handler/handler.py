"""
File Handler Component

Main interface for file operations in the Telegram Parser-Inviter Bot.
Provides batch processing, memory-efficient operations, and temporary file management.
"""

import os
import tempfile
import shutil
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging

from src.models.user_info import UserInfo
from .txt_generator import (
    generate_users_file,
    read_users_file,
    validate_file_format,
    split_large_file,
    merge_files,
    calculate_stats,
)

# Configure logging
logger = logging.getLogger(__name__)


class FileHandler:
    """Main file handler for TXT operations with large file support."""
    
    def __init__(self, temp_dir: Optional[str] = None):
        """Initialize file handler.
        
        Args:
            temp_dir: Directory for temporary files. If None, uses system temp directory.
        """
        self.temp_dir = temp_dir or tempfile.gettempdir()
        self.created_temp_files: List[str] = []
        
        # Ensure temp directory exists
        os.makedirs(self.temp_dir, exist_ok=True)
    
    async def generate_output_file(
        self,
        users: List[UserInfo],
        source_chat: str,
        output_dir: str,
        filename_template: str = "parsed_users_{timestamp}.txt"
    ) -> Dict[str, Any]:
        """Generate output file with user information.
        
        Args:
            users: List of UserInfo objects.
            source_chat: Source chat identifier or link.
            output_dir: Directory where to save the file.
            filename_template: Template for filename with {timestamp} placeholder.
            
        Returns:
            Dict[str, Any]: Dictionary with operation results including file path and statistics.
        """
        if not users:
            return {
                'success': False,
                'error': 'No users to write to file',
                'file_path': None,
                'stats': {},
            }
        
        # Create output directory if it doesn't exist
        os.makedirs(output_dir, exist_ok=True)
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = filename_template.format(timestamp=timestamp)
        output_path = os.path.join(output_dir, filename)
        
        try:
            # Calculate statistics
            stats = calculate_stats(users)
            
            # Generate file
            file_path = generate_users_file(users, source_chat, output_path)
            
            # Verify file was created
            if not os.path.exists(file_path):
                raise IOError(f"Failed to create file: {file_path}")
            
            logger.info(f"Generated output file: {file_path} with {len(users)} users")
            
            return {
                'success': True,
                'file_path': file_path,
                'file_size': os.path.getsize(file_path),
                'stats': stats,
                'users_count': len(users),
                'unique_users': stats.get('unique_users', 0),
                'duplicates_skipped': stats.get('duplicates_skipped', 0),
                'cannot_add_count': stats.get('cannot_add_count', 0),
            }
            
        except Exception as e:
            logger.error(f"Failed to generate output file: {e}")
            return {
                'success': False,
                'error': str(e),
                'file_path': None,
                'stats': {},
            }
    
    async def process_input_file(
        self,
        file_path: str,
        validate: bool = True,
        remove_duplicates: bool = True
    ) -> Dict[str, Any]:
        """Process input TXT file with user information.
        
        Args:
            file_path: Path to input TXT file.
            validate: Whether to validate file format before processing.
            remove_duplicates: Whether to remove duplicate users.
            
        Returns:
            Dict[str, Any]: Dictionary with processing results.
        """
        if not os.path.exists(file_path):
            return {
                'success': False,
                'error': f'File not found: {file_path}',
                'users': [],
                'stats': {},
            }
        
        # Validate file format if requested
        if validate and not validate_file_format(file_path):
            return {
                'success': False,
                'error': 'Invalid file format',
                'users': [],
                'stats': {},
            }
        
        try:
            # Read users from file
            users = read_users_file(file_path)
            
            if not users:
                return {
                    'success': False,
                    'error': 'No valid users found in file',
                    'users': [],
                    'stats': {},
                }
            
            # Remove duplicates if requested
            if remove_duplicates:
                unique_users = []
                seen_user_ids = set()
                
                for user in users:
                    if user.user_id not in seen_user_ids:
                        seen_user_ids.add(user.user_id)
                        unique_users.append(user)
                
                users = unique_users
            
            # Calculate statistics
            stats = calculate_stats(users)
            
            logger.info(f"Processed input file: {file_path} with {len(users)} users")
            
            return {
                'success': True,
                'users': users,
                'stats': stats,
                'total_users': len(users),
                'unique_users': stats.get('unique_users', 0),
                'duplicates_removed': stats.get('duplicates_skipped', 0),
                'cannot_add_count': stats.get('cannot_add_count', 0),
            }
            
        except Exception as e:
            logger.error(f"Failed to process input file {file_path}: {e}")
            return {
                'success': False,
                'error': str(e),
                'users': [],
                'stats': {},
            }
    
    async def create_temp_file(
        self,
        users: List[UserInfo],
        source_chat: str = "temp",
        prefix: str = "temp_users_"
    ) -> Optional[str]:
        """Create temporary file with user information.
        
        Args:
            users: List of UserInfo objects.
            source_chat: Source chat identifier for metadata.
            prefix: Prefix for temporary filename.
            
        Returns:
            Optional[str]: Path to created temporary file, or None if failed.
        """
        if not users:
            return None
        
        try:
            # Create temporary file
            temp_fd, temp_path = tempfile.mkstemp(
                prefix=prefix,
                suffix='.txt',
                dir=self.temp_dir
            )
            os.close(temp_fd)
            
            # Write users to temporary file
            generate_users_file(users, source_chat, temp_path)
            
            # Track temporary file for cleanup
            self.created_temp_files.append(temp_path)
            
            logger.debug(f"Created temporary file: {temp_path}")
            return temp_path
            
        except Exception as e:
            logger.error(f"Failed to create temporary file: {e}")
            return None
    
    async def cleanup_temp_files(self) -> int:
        """Clean up all created temporary files.
        
        Returns:
            int: Number of files successfully cleaned up.
        """
        cleaned_count = 0
        
        for temp_path in self.created_temp_files:
            try:
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
                    cleaned_count += 1
                    logger.debug(f"Cleaned up temporary file: {temp_path}")
            except Exception as e:
                logger.warning(f"Failed to clean up temporary file {temp_path}: {e}")
        
        self.created_temp_files = []
        return cleaned_count
    
    async def batch_process_large_file(
        self,
        file_path: str,
        batch_size: int = 1000,
        callback: Optional[callable] = None
    ) -> Dict[str, Any]:
        """Process large file in batches for memory efficiency.
        
        Args:
            file_path: Path to large input file.
            batch_size: Number of users to process in each batch.
            callback: Optional callback function to call after each batch.
                     Receives batch number, total users processed, and current batch users.
                     
        Returns:
            Dict[str, Any]: Dictionary with batch processing results.
        """
        if not os.path.exists(file_path):
            return {
                'success': False,
                'error': f'File not found: {file_path}',
                'total_users': 0,
                'batches_processed': 0,
            }
        
        if not validate_file_format(file_path):
            return {
                'success': False,
                'error': 'Invalid file format',
                'total_users': 0,
                'batches_processed': 0,
            }
        
        try:
            total_users = 0
            batch_count = 0
            all_users: List[UserInfo] = []
            
            # Read file line by line to process in batches
            with open(file_path, 'r', encoding='utf-8') as f:
                current_batch: List[UserInfo] = []
                
                for line in f:
                    line = line.strip()
                    
                    # Skip empty lines and metadata
                    if not line or line.startswith('#'):
                        continue
                    
                    # Parse user line
                    user = parse_user_line(line)
                    if user:
                        current_batch.append(user)
                        total_users += 1
                        
                        # Process batch when it reaches batch_size
                        if len(current_batch) >= batch_size:
                            all_users.extend(current_batch)
                            batch_count += 1
                            
                            # Call callback if provided
                            if callback:
                                await callback(batch_count, total_users, current_batch)
                            
                            current_batch = []
                
                # Process remaining users in last batch
                if current_batch:
                    all_users.extend(current_batch)
                    batch_count += 1
                    
                    if callback:
                        await callback(batch_count, total_users, current_batch)
            
            # Calculate statistics
            stats = calculate_stats(all_users)
            
            logger.info(f"Batch processed file {file_path}: {total_users} users in {batch_count} batches")
            
            return {
                'success': True,
                'total_users': total_users,
                'unique_users': stats.get('unique_users', 0),
                'batches_processed': batch_count,
                'users': all_users,
                'stats': stats,
            }
            
        except Exception as e:
            logger.error(f"Failed to batch process file {file_path}: {e}")
            return {
                'success': False,
                'error': str(e),
                'total_users': 0,
                'batches_processed': 0,
            }
    
    async def split_and_process_large_file(
        self,
        file_path: str,
        max_users_per_file: int = 5000,
        output_dir: Optional[str] = None
    ) -> Dict[str, Any]:
        """Split large file and process each part.
        
        Args:
            file_path: Path to large input file.
            max_users_per_file: Maximum users per split file.
            output_dir: Directory for split files. If None, uses temp directory.
            
        Returns:
            Dict[str, Any]: Dictionary with split processing results.
        """
        if not os.path.exists(file_path):
            return {
                'success': False,
                'error': f'File not found: {file_path}',
                'split_files': [],
                'total_users': 0,
            }
        
        output_dir = output_dir or self.temp_dir
        
        try:
            # Split the large file
            split_files = split_large_file(file_path, output_dir, max_users_per_file)
            
            # Process each split file
            results = []
            total_users = 0
            
            for split_file in split_files:
                result = await self.process_input_file(split_file)
                if result['success']:
                    results.append({
                        'file_path': split_file,
                        'users_count': result['total_users'],
                        'stats': result['stats'],
                    })
                    total_users += result['total_users']
            
            logger.info(f"Split and processed file {file_path}: {len(split_files)} files, {total_users} total users")
            
            return {
                'success': True,
                'split_files': split_files,
                'file_count': len(split_files),
                'total_users': total_users,
                'results': results,
            }
            
        except Exception as e:
            logger.error(f"Failed to split and process file {file_path}: {e}")
            return {
                'success': False,
                'error': str(e),
                'split_files': [],
                'total_users': 0,
            }
    
    async def validate_and_repair_file(
        self,
        file_path: str,
        backup: bool = True
    ) -> Dict[str, Any]:
        """Validate file format and attempt to repair if needed.
        
        Args:
            file_path: Path to file to validate and repair.
            backup: Whether to create backup before repairing.
            
        Returns:
            Dict[str, Any]: Dictionary with validation and repair results.
        """
        if not os.path.exists(file_path):
            return {
                'success': False,
                'error': f'File not found: {file_path}',
                'valid': False,
                'repaired': False,
            }
        
        try:
            # Check if file is valid
            if validate_file_format(file_path):
                return {
                    'success': True,
                    'valid': True,
                    'repaired': False,
                    'message': 'File is already valid',
                }
            
            # Try to read file anyway (might be partially valid)
            users = read_users_file(file_path)
            
            if not users:
                return {
                    'success': False,
                    'valid': False,
                    'repaired': False,
                    'error': 'No valid users found in file',
                }
            
            # Create backup if requested
            backup_path = None
            if backup:
                backup_path = f"{file_path}.backup"
                shutil.copy2(file_path, backup_path)
                logger.info(f"Created backup: {backup_path}")
            
            # Recreate file with valid users
            stats = calculate_stats(users)
            
            # Generate new file with same name
            # Use original metadata source if we can extract it
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                first_line = f.readline().strip()
            
            source_chat = "repaired_file"
            if first_line.startswith('# Source: '):
                source_chat = first_line.replace('# Source: ', '')
            
            generate_users_file(users, source_chat, file_path)
            
            logger.info(f"Repaired file {file_path}: {len(users)} users recovered")
            
            return {
                'success': True,
                'valid': True,
                'repaired': True,
                'users_recovered': len(users),
                'stats': stats,
                'backup_path': backup_path,
            }
            
        except Exception as e:
            logger.error(f"Failed to validate and repair file {file_path}: {e}")
            return {
                'success': False,
                'error': str(e),
                'valid': False,
                'repaired': False,
            }


# Helper function to parse user line (import from txt_generator)
from .txt_generator import parse_user_line


# Export main interface
__all__ = ['FileHandler']