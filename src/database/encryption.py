"""
AES-256 encryption for sensitive session data.
"""

import os
import base64
from typing import Optional
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


class AESEncryption:
    """AES-256 encryption with Fernet symmetric encryption."""
    
    def __init__(self, encryption_key: Optional[str] = None):
        """
        Initialize encryption system.
        
        Args:
            encryption_key: Base64 encoded encryption key (generated if None)
        """
        if encryption_key:
            self.key = base64.urlsafe_b64decode(encryption_key)
        else:
            self.key = self._generate_key()
            
        self.cipher = Fernet(base64.urlsafe_b64encode(self.key))
        
    def _generate_key(self) -> bytes:
        """
        Generate a secure encryption key.
        
        Returns:
            Encryption key bytes
        """
        # Generate random salt
        salt = os.urandom(16)
        
        # Use PBKDF2 to derive key from password
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        
        # Use environment variable or random bytes as password
        password = os.environ.get("ENCRYPTION_PASSWORD", os.urandom(32))
        if isinstance(password, str):
            password = password.encode()
            
        key = kdf.derive(password)
        return key
        
    async def encrypt(self, data: str) -> str:
        """
        Encrypt string data.
        
        Args:
            data: String data to encrypt
            
        Returns:
            Base64 encoded encrypted data
        """
        encrypted = self.cipher.encrypt(data.encode())
        return base64.urlsafe_b64encode(encrypted).decode()
        
    async def decrypt(self, encrypted_data: str) -> str:
        """
        Decrypt encrypted data.
        
        Args:
            encrypted_data: Base64 encoded encrypted data
            
        Returns:
            Decrypted string data
        """
        encrypted_bytes = base64.urlsafe_b64decode(encrypted_data)
        decrypted = self.cipher.decrypt(encrypted_bytes)
        return decrypted.decode()
        
    def get_key_base64(self) -> str:
        """
        Get the encryption key in base64 format for storage.
        
        Returns:
            Base64 encoded encryption key
        """
        return base64.urlsafe_b64encode(self.key).decode()
        
    @staticmethod
    async def encrypt_file(input_path: str, output_path: str, key: Optional[bytes] = None) -> None:
        """
        Encrypt a file using AES-256.
        
        Args:
            input_path: Path to input file
            output_path: Path to output encrypted file
            key: Encryption key (generated if None)
        """
        if key is None:
            key = AESEncryption().key
            
        cipher = Fernet(base64.urlsafe_b64encode(key))
        
        with open(input_path, 'rb') as f:
            data = f.read()
            
        encrypted = cipher.encrypt(data)
        
        with open(output_path, 'wb') as f:
            f.write(encrypted)
            
    @staticmethod
    async def decrypt_file(input_path: str, output_path: str, key: bytes) -> None:
        """
        Decrypt an encrypted file.
        
        Args:
            input_path: Path to encrypted file
            output_path: Path to output decrypted file
            key: Encryption key
        """
        cipher = Fernet(base64.urlsafe_b64encode(key))
        
        with open(input_path, 'rb') as f:
            encrypted = f.read()
            
        decrypted = cipher.decrypt(encrypted)
        
        with open(output_path, 'wb') as f:
            f.write(decrypted)
            
    @staticmethod
    def generate_new_key() -> str:
        """
        Generate a new encryption key.
        
        Returns:
            Base64 encoded encryption key
        """
        encryption = AESEncryption()
        return encryption.get_key_base64()