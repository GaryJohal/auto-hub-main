import os
import base64
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

def get_fernet_instance():
    # Use ENCRYPTION_SECRET from env as the master password, default to a hardcoded one for dev if not found
    password = os.getenv("ENCRYPTION_SECRET", "super_secret_master_password").encode()
    # Use ENCRYPTION_SALT from env, default to a hardcoded one for dev if not found
    salt = os.getenv("ENCRYPTION_SALT", "super_secret_salt").encode()
    
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=480000,
    )
    key = base64.urlsafe_b64encode(kdf.derive(password))
    return Fernet(key)

def encrypt_value(value: str) -> str:
    if not value:
        return None
    f = get_fernet_instance()
    return f.encrypt(value.encode()).decode()

def decrypt_value(encrypted_value: str) -> str:
    if not encrypted_value:
        return None
    f = get_fernet_instance()
    return f.decrypt(encrypted_value.encode()).decode()
