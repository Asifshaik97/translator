"""
config.py
---------
Central configuration for the Secure Image Steganography application.
No database, no session secrets tied to user data — everything here is
stateless application configuration only.
"""
import os


class Config:
    # Flask
    SECRET_KEY = os.environ.get('SECRET_KEY', os.urandom(32).hex())
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload size

    # File validation
    ALLOWED_EXTENSIONS = {'png', 'bmp'}

    # Cryptography
    PBKDF2_ITERATIONS = 100_000
    SALT_SIZE = 16          # bytes
    IV_SIZE = 16            # bytes (AES block size)
    VERIFY_HASH_SIZE = 32   # bytes (SHA-256 digest)
    AES_KEY_SIZE = 32       # bytes -> AES-256

    # Steganography payload framing
    MAGIC_HEADER = b'STG1'      # 4 bytes, identifies a valid payload
    END_MARKER = b'STEGEND!'    # 8 bytes, marks end of payload
    VERSION = 1

    # Message limits
    MAX_MESSAGE_BYTES = 5_000_000
    MIN_PASSWORD_LENGTH = 4

    # Procedural image generation
    GENERATED_IMAGE_RESOLUTIONS = {
        'square': (1024, 1024),
        'widescreen': (1920, 1080),
    }
    DEFAULT_GENERATED_RESOLUTION = 'square'
    MAX_GENERATED_PIXELS = 1920 * 1080  # safety cap on custom resolutions
    GENERATED_IMAGE_STYLES = [
        'gradient_mesh', 'geometric_polygons', 'fractal_bloom', 'flow_lines'
    ]
