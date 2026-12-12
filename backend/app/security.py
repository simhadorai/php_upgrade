import os
from cryptography.fernet import Fernet, InvalidToken


def _fernet() -> Fernet:
    try:
        # Compose injects this value in deployed environments. The fallback is
        # only for local developer tests and must be replaced in production.
        key = os.getenv("ENCRYPTION_KEY", "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=")
        return Fernet(key.encode())
    except Exception as error:
        raise RuntimeError("ENCRYPTION_KEY must be a valid Fernet key.") from error


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt_secret(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken as error:
        raise RuntimeError("Stored Bitbucket credential cannot be decrypted with the configured ENCRYPTION_KEY.") from error
