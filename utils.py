"""
utils.py
--------
Input and file validation helpers shared across API routes. Images are
validated and processed entirely in memory — nothing is written to disk,
so no uploaded image or generated stego image ever persists on the server.
"""
import io
import numpy as np
import cv2
from PIL import Image, UnidentifiedImageError

from config import Config


class ValidationError(Exception):
    """Raised when user-supplied input fails validation."""
    pass


def allowed_filename(filename: str) -> bool:
    return (
        '.' in filename and
        filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS
    )


def validate_image_file(file_storage) -> Image.Image:
    """
    Validate an uploaded file is a real, readable PNG or BMP image and
    return it as an in-memory Pillow Image. Never touches the filesystem.
    """
    if file_storage is None or file_storage.filename == '':
        raise ValidationError("Please choose an image file to upload.")

    if not allowed_filename(file_storage.filename):
        raise ValidationError("Only PNG and BMP image formats are supported.")

    try:
        raw_bytes = file_storage.read()
        if not raw_bytes:
            raise ValidationError("The uploaded file is empty.")

        # Verify integrity first (this closes the buffer for further reads)
        verify_buffer = io.BytesIO(raw_bytes)
        image_check = Image.open(verify_buffer)
        image_check.verify()

        # Re-open a fresh buffer for actual use since verify() invalidates it
        image = Image.open(io.BytesIO(raw_bytes))
        image.load()

        _cross_validate_with_opencv(raw_bytes, image)
        return image

    except ValidationError:
        raise
    except UnidentifiedImageError:
        raise ValidationError("The uploaded file is not a valid PNG or BMP image.")
    except Exception:
        raise ValidationError("The uploaded file could not be read as an image.")


def _cross_validate_with_opencv(raw_bytes: bytes, pil_image: Image.Image) -> None:
    """
    Defense-in-depth check: independently decode the same bytes with OpenCV
    and confirm the dimensions agree with Pillow's reading. A mismatch or
    decode failure here indicates a malformed, truncated, or maliciously
    crafted file that Pillow alone might still tolerate.
    """
    buffer = np.frombuffer(raw_bytes, dtype=np.uint8)
    decoded = cv2.imdecode(buffer, cv2.IMREAD_UNCHANGED)

    if decoded is None:
        raise ValidationError("The uploaded file could not be verified as a valid image.")

    cv_height, cv_width = decoded.shape[:2]
    pil_width, pil_height = pil_image.size

    if (cv_width, cv_height) != (pil_width, pil_height):
        raise ValidationError("The uploaded image failed integrity verification.")


def validate_password(password: str) -> None:
    if password is None or len(password.strip()) == 0:
        raise ValidationError("A password is required.")
    if len(password) < Config.MIN_PASSWORD_LENGTH:
        raise ValidationError(
            f"Password must be at least {Config.MIN_PASSWORD_LENGTH} characters long."
        )


def validate_message(message: str) -> None:
    if message is None or len(message.strip()) == 0:
        raise ValidationError("Secret message cannot be empty.")
    if len(message.encode('utf-8')) > Config.MAX_MESSAGE_BYTES:
        raise ValidationError("Secret message is too large.")
