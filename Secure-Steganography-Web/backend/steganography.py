"""
steganography.py
-----------------
Manual LSB (Least Significant Bit) steganography implementation.

Payload layout embedded inside the image (all fields raw bytes, no base64,
to keep capacity requirements as small as possible):

    MAGIC_HEADER   (4 bytes)   -> b'STG1', identifies a valid payload
    VERSION        (1 byte)
    SALT           (16 bytes)  -> PBKDF2 salt
    IV             (16 bytes)  -> AES-CBC initialization vector
    VERIFY_HASH    (32 bytes)  -> password verification data (SHA-256)
    CIPHERTEXT_LEN (4 bytes)   -> big-endian uint32
    CIPHERTEXT     (N bytes)
    END_MARKER     (8 bytes)   -> b'STEGEND!'

Only the least significant bit of each Red, Green, and Blue channel value
is modified; the alpha channel (if present) is left untouched so
transparency is preserved exactly.
"""
import struct
import numpy as np
from PIL import Image

from config import Config


class SteganographyError(Exception):
    """Raised for any embedding/extraction failure."""
    pass


# ---------------------------------------------------------------------------
# Bit <-> byte helpers
# ---------------------------------------------------------------------------

def _bytes_to_bits(data: bytes) -> np.ndarray:
    return np.unpackbits(np.frombuffer(data, dtype=np.uint8))


def _bits_to_bytes(bits: np.ndarray) -> bytes:
    usable_len = (len(bits) // 8) * 8
    return np.packbits(bits[:usable_len]).tobytes()


# ---------------------------------------------------------------------------
# Payload framing
# ---------------------------------------------------------------------------

def build_payload(ciphertext: bytes, salt: bytes, iv: bytes, verify_hash: bytes) -> bytes:
    """Assemble the full binary payload that will be hidden in the image."""
    return (
        Config.MAGIC_HEADER +
        bytes([Config.VERSION]) +
        salt +
        iv +
        verify_hash +
        struct.pack('>I', len(ciphertext)) +
        ciphertext +
        Config.END_MARKER
    )


def _fixed_header_length() -> int:
    """Length, in bytes, of every field before the variable-length ciphertext."""
    return (
        len(Config.MAGIC_HEADER) + 1 +
        Config.SALT_SIZE + Config.IV_SIZE +
        Config.VERIFY_HASH_SIZE + 4
    )


def parse_payload(payload: bytes) -> dict:
    """Parse a fully-extracted payload back into its component fields."""
    offset = 0

    magic = payload[offset:offset + len(Config.MAGIC_HEADER)]
    if magic != Config.MAGIC_HEADER:
        raise SteganographyError(
            "No hidden message was found in this image, or the image has been altered."
        )
    offset += len(Config.MAGIC_HEADER)

    version = payload[offset]
    offset += 1

    salt = payload[offset:offset + Config.SALT_SIZE]
    offset += Config.SALT_SIZE

    iv = payload[offset:offset + Config.IV_SIZE]
    offset += Config.IV_SIZE

    verify_hash = payload[offset:offset + Config.VERIFY_HASH_SIZE]
    offset += Config.VERIFY_HASH_SIZE

    ct_len = struct.unpack('>I', payload[offset:offset + 4])[0]
    offset += 4

    ciphertext = payload[offset:offset + ct_len]
    offset += ct_len

    end_marker = payload[offset:offset + len(Config.END_MARKER)]
    if end_marker != Config.END_MARKER:
        raise SteganographyError("Hidden data is incomplete or the image has been modified.")

    return {
        'version': version,
        'salt': salt,
        'iv': iv,
        'verify_hash': verify_hash,
        'ciphertext': ciphertext,
    }


# ---------------------------------------------------------------------------
# Capacity
# ---------------------------------------------------------------------------

def get_image_capacity_bytes(image: Image.Image) -> int:
    """Maximum number of payload bytes that can be hidden (RGB channels only)."""
    width, height = image.size
    return (width * height * 3) // 8


# ---------------------------------------------------------------------------
# Embedding
# ---------------------------------------------------------------------------

def embed_payload(image: Image.Image, payload: bytes) -> Image.Image:
    """
    Embed `payload` into the LSBs of the image's R, G, B channels, in raster
    (row-major) order. Returns a new Image; the input image is not mutated.
    """
    has_alpha = image.mode in ('RGBA', 'LA') or (image.mode == 'P' and 'transparency' in image.info)
    working = image.convert('RGBA') if has_alpha else image.convert('RGB')

    arr = np.array(working)
    rgb = arr[:, :, :3]
    flat_rgb = rgb.reshape(-1).copy()

    bits = _bytes_to_bits(payload)
    capacity_bits = flat_rgb.size

    if bits.size > capacity_bits:
        capacity_bytes = capacity_bits // 8
        raise SteganographyError(
            f"Message is too large for this image. This image can hold up to "
            f"{capacity_bytes} bytes of hidden data, but {len(payload)} bytes are required. "
            f"Please use a larger image or shorten your message."
        )

    flat_rgb[:bits.size] = (flat_rgb[:bits.size] & 0xFE) | bits

    arr[:, :, :3] = flat_rgb.reshape(rgb.shape)
    return Image.fromarray(arr, mode='RGBA' if has_alpha else 'RGB')


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------

def extract_payload(image: Image.Image) -> bytes:
    """
    Extract the hidden payload from an image's LSBs. Reads the fixed-size
    header first to learn the ciphertext length, then reads exactly enough
    bits to cover the complete payload plus its end marker.
    """
    has_alpha = image.mode in ('RGBA', 'LA')
    working = image.convert('RGBA') if has_alpha else image.convert('RGB')

    arr = np.array(working)
    flat_rgb = arr[:, :, :3].reshape(-1)

    fixed_header_bytes = _fixed_header_length()
    fixed_header_bits = fixed_header_bytes * 8

    if flat_rgb.size < fixed_header_bits:
        raise SteganographyError("This image is too small to contain a valid hidden message.")

    header_bits = flat_rgb[:fixed_header_bits] & 1
    header_bytes = _bits_to_bytes(header_bits)

    if header_bytes[:len(Config.MAGIC_HEADER)] != Config.MAGIC_HEADER:
        raise SteganographyError(
            "No hidden message was found in this image, or the image has been altered."
        )

    ct_len = struct.unpack('>I', header_bytes[-4:])[0]
    total_bytes = fixed_header_bytes + ct_len + len(Config.END_MARKER)
    total_bits = total_bytes * 8

    if flat_rgb.size < total_bits:
        raise SteganographyError("Hidden data is incomplete or the image has been modified.")

    all_bits = flat_rgb[:total_bits] & 1
    return _bits_to_bytes(all_bits)
