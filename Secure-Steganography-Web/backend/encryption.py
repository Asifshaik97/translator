"""
encryption.py
-------------
AES-256-CBC encryption module.

Design notes:
- The user's password is NEVER stored anywhere, in any form.
- A random salt + PBKDF2-HMAC-SHA256 derives a 256-bit AES key from the
  password. The salt is embedded in the stego image (it is not secret;
  it only needs to be unique) so the same key can be re-derived later.
- A "verification hash" (SHA-256 over the derived key + salt + a fixed
  label) is embedded alongside the ciphertext. On extraction, the same
  hash is recomputed from the candidate password and compared using a
  constant-time comparison. This lets the app say "Incorrect Password"
  without ever decrypting anything or storing the real key/password.
"""
import os
import hmac
import hashlib

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import padding as sym_padding

from config import Config

_AES_BLOCK_SIZE_BITS = 128  # AES block size is always 128 bits (16 bytes)


class EncryptionError(Exception):
    """Raised for any encryption, decryption, or key-derivation failure."""
    pass


def generate_salt() -> bytes:
    return os.urandom(Config.SALT_SIZE)


def generate_iv() -> bytes:
    return os.urandom(Config.IV_SIZE)


def derive_key(password: str, salt: bytes) -> bytes:
    """Derive a 256-bit AES key from a password and salt via PBKDF2-HMAC-SHA256."""
    if not password:
        raise EncryptionError("Password cannot be empty.")
    try:
        return hashlib.pbkdf2_hmac(
            'sha256',
            password.encode('utf-8'),
            salt,
            Config.PBKDF2_ITERATIONS,
            dklen=Config.AES_KEY_SIZE
        )
    except Exception as exc:
        raise EncryptionError(f"Key derivation failed: {exc}")


def generate_verification_hash(key: bytes, salt: bytes) -> bytes:
    """
    Produce embeddable password-verification data. This is NOT the AES key
    and cannot be reversed into the password or the key.
    """
    return hashlib.sha256(key + salt + b'VERIFY').digest()


def _constant_time_compare(a: bytes, b: bytes) -> bool:
    return hmac.compare_digest(a, b)


def encrypt_message(message: str, password: str) -> dict:
    """
    Encrypt a plaintext message with AES-256-CBC.

    Returns:
        dict with keys: ciphertext, salt, iv, verify_hash (all raw bytes)
    """
    if not message:
        raise EncryptionError("Message cannot be empty.")

    try:
        salt = generate_salt()
        iv = generate_iv()
        key = derive_key(password, salt)
        verify_hash = generate_verification_hash(key, salt)

        padder = sym_padding.PKCS7(_AES_BLOCK_SIZE_BITS).padder()
        padded_data = padder.update(message.encode('utf-8')) + padder.finalize()

        encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        ciphertext = encryptor.update(padded_data) + encryptor.finalize()

        return {
            'ciphertext': ciphertext,
            'salt': salt,
            'iv': iv,
            'verify_hash': verify_hash,
        }
    except EncryptionError:
        raise
    except Exception as exc:
        raise EncryptionError(f"Encryption failed: {exc}")


def decrypt_message(ciphertext: bytes, salt: bytes, iv: bytes,
                     verify_hash: bytes, password: str) -> str:
    """
    Verify the password against the embedded verification hash, then
    decrypt. Raises EncryptionError("Incorrect Password") on any mismatch
    or corruption — callers should treat this message as the canonical
    "wrong password" signal to show the user.
    """
    try:
        key = derive_key(password, salt)
        expected_hash = generate_verification_hash(key, salt)

        if not _constant_time_compare(expected_hash, verify_hash):
            raise EncryptionError("Incorrect Password")

        decryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
        padded_plaintext = decryptor.update(ciphertext) + decryptor.finalize()

        unpadder = sym_padding.PKCS7(_AES_BLOCK_SIZE_BITS).unpadder()
        plaintext = unpadder.update(padded_plaintext) + unpadder.finalize()
        return plaintext.decode('utf-8')

    except EncryptionError:
        raise
    except Exception:
        # Padding errors, UTF-8 decode errors, etc. all collapse to the
        # same user-facing message so nothing about the key is leaked.
        raise EncryptionError("Incorrect Password")
