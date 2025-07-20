import os
from cryptography.fernet import Fernet

# Use fernet to encrypt
FERNET_KEY = os.environ.get("FERNET_SECRET_KEY")

if not FERNET_KEY:
    raise ValueError("Missing FERNET_SECRET_KEY environment variable")

fernet = Fernet(FERNET_KEY)

def encrypt_file_content(file):
    file_content = file.read()
    encrypted_content = fernet.encrypt(file_content)
    return encrypted_content

def decrypt_file_content(encrypted_file_path):
    with open(encrypted_file_path, 'rb') as f:
        encrypted_content = f.read()
    decrypted_content = fernet.decrypt(encrypted_content)
    return decrypted_content