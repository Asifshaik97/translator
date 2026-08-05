"""
routes.py
---------
REST API blueprint. No authentication, sessions, or database — every API
call is fully self-contained. Uploaded images and generated stego images
are processed entirely in memory and are never written to disk.

Endpoints:
    POST /api/encrypt  -> encrypt a message, return ciphertext + metadata (JSON)
    POST /api/decrypt  -> decrypt a ciphertext + metadata package (JSON)
    POST /api/hide     -> encrypt + embed message into an image, return stego PNG
    POST /api/extract  -> extract + decrypt a message from a stego image (JSON)
"""
import io
import base64
import traceback

from flask import Blueprint, request, jsonify, send_file

from encryption import encrypt_message, decrypt_message, EncryptionError
from steganography import (
    build_payload, parse_payload, embed_payload, extract_payload,
    get_image_capacity_bytes, SteganographyError
)
from image_generator import generate_procedural_image, image_to_png_bytes, ImageGenerationError
from utils import validate_image_file, validate_password, validate_message, ValidationError
from config import Config

api_bp = Blueprint('api', __name__)


@api_bp.errorhandler(413)
def handle_file_too_large(_err):
    return jsonify({
        'success': False,
        'error': 'The uploaded file exceeds the 16 MB size limit.'
    }), 413


# ---------------------------------------------------------------------------
# POST /api/generate-image  (procedural cover-image generator)
# ---------------------------------------------------------------------------
@api_bp.route('/generate-image', methods=['POST'])
def api_generate_image():
    """
    Generate a brand-new, unique procedural cover image on demand, entirely
    in memory. No external APIs, no cloud services, no disk writes — the
    image is built, streamed back to the client, and then exists only in
    the browser. There is nothing to clean up server-side because nothing
    is ever persisted in the first place.
    """
    try:
        data = request.get_json(force=True, silent=True) or {}
        resolution_key = data.get('resolution', Config.DEFAULT_GENERATED_RESOLUTION)
        style = data.get('style', 'random')

        if resolution_key in Config.GENERATED_IMAGE_RESOLUTIONS:
            width, height = Config.GENERATED_IMAGE_RESOLUTIONS[resolution_key]
        else:
            width, height = Config.GENERATED_IMAGE_RESOLUTIONS[Config.DEFAULT_GENERATED_RESOLUTION]

        image = generate_procedural_image(width, height, style=style)
        png_bytes = image_to_png_bytes(image)

        buffer = io.BytesIO(png_bytes)
        buffer.seek(0)

        return send_file(
            buffer,
            mimetype='image/png',
            as_attachment=False,
            download_name='generated_cover.png'
        )

    except ImageGenerationError as exc:
        return jsonify({'success': False, 'error': str(exc)}), 400
    except Exception:
        traceback.print_exc()
        return jsonify({'success': False, 'error': 'Failed to generate an image. Please try again.'}), 500


# ---------------------------------------------------------------------------
# POST /api/encrypt  (standalone AES utility endpoint)
# ---------------------------------------------------------------------------
@api_bp.route('/encrypt', methods=['POST'])
def api_encrypt():
    try:
        data = request.get_json(force=True, silent=True) or {}
        message = data.get('message', '')
        password = data.get('password', '')

        validate_message(message)
        validate_password(password)

        result = encrypt_message(message, password)
        return jsonify({
            'success': True,
            'ciphertext': base64.b64encode(result['ciphertext']).decode('ascii'),
            'salt': base64.b64encode(result['salt']).decode('ascii'),
            'iv': base64.b64encode(result['iv']).decode('ascii'),
            'verify_hash': base64.b64encode(result['verify_hash']).decode('ascii'),
        })
    except (ValidationError, EncryptionError) as exc:
        return jsonify({'success': False, 'error': str(exc)}), 400
    except Exception:
        traceback.print_exc()
        return jsonify({'success': False, 'error': 'Encryption failed unexpectedly.'}), 500


# ---------------------------------------------------------------------------
# POST /api/decrypt  (standalone AES utility endpoint)
# ---------------------------------------------------------------------------
@api_bp.route('/decrypt', methods=['POST'])
def api_decrypt():
    try:
        data = request.get_json(force=True, silent=True) or {}
        password = data.get('password', '')
        validate_password(password)

        try:
            ciphertext = base64.b64decode(data.get('ciphertext', ''))
            salt = base64.b64decode(data.get('salt', ''))
            iv = base64.b64decode(data.get('iv', ''))
            verify_hash = base64.b64decode(data.get('verify_hash', ''))
        except Exception:
            raise ValidationError("Encrypted payload data is malformed.")

        message = decrypt_message(ciphertext, salt, iv, verify_hash, password)
        return jsonify({'success': True, 'message': message})

    except ValidationError as exc:
        return jsonify({'success': False, 'error': str(exc)}), 400
    except EncryptionError as exc:
        return jsonify({'success': False, 'error': str(exc)}), 401
    except Exception:
        traceback.print_exc()
        return jsonify({'success': False, 'error': 'Decryption failed unexpectedly.'}), 500


# ---------------------------------------------------------------------------
# POST /api/hide  (main "Hide Message" pipeline)
# ---------------------------------------------------------------------------
@api_bp.route('/hide', methods=['POST'])
def api_hide():
    try:
        image_file = request.files.get('image')
        message = request.form.get('message', '')
        password = request.form.get('password', '')

        image = validate_image_file(image_file)
        validate_message(message)
        validate_password(password)

        capacity = get_image_capacity_bytes(image)
        if len(message.encode('utf-8')) > capacity:
            raise SteganographyError(
                f"Message is too large for this image. Approximate capacity: "
                f"{capacity} bytes. Please use a larger image or a shorter message."
            )

        enc = encrypt_message(message, password)
        payload = build_payload(enc['ciphertext'], enc['salt'], enc['iv'], enc['verify_hash'])
        stego_image = embed_payload(image, payload)

        buffer = io.BytesIO()
        stego_image.save(buffer, format='PNG', optimize=True)
        buffer.seek(0)

        return send_file(
            buffer,
            mimetype='image/png',
            as_attachment=True,
            download_name='stego_image.png'
        )

    except (ValidationError, EncryptionError, SteganographyError) as exc:
        return jsonify({'success': False, 'error': str(exc)}), 400
    except Exception:
        traceback.print_exc()
        return jsonify({'success': False, 'error': 'An unexpected error occurred while hiding the message.'}), 500


# ---------------------------------------------------------------------------
# POST /api/extract  (main "Extract Message" pipeline)
# ---------------------------------------------------------------------------
@api_bp.route('/extract', methods=['POST'])
def api_extract():
    try:
        image_file = request.files.get('image')
        password = request.form.get('password', '')

        image = validate_image_file(image_file)
        validate_password(password)

        raw_payload = extract_payload(image)
        parsed = parse_payload(raw_payload)

        message = decrypt_message(
            parsed['ciphertext'], parsed['salt'], parsed['iv'],
            parsed['verify_hash'], password
        )
        return jsonify({'success': True, 'message': message})

    except ValidationError as exc:
        return jsonify({'success': False, 'error': str(exc)}), 400
    except SteganographyError as exc:
        return jsonify({'success': False, 'error': str(exc)}), 400
    except EncryptionError as exc:
        # Covers the "Incorrect Password" case specifically
        return jsonify({'success': False, 'error': str(exc)}), 401
    except Exception:
        traceback.print_exc()
        return jsonify({'success': False, 'error': 'An unexpected error occurred while extracting the message.'}), 500
