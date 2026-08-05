# CipherPixel — Secure Image Steganography with AES-256 Encryption

A Final Year Diploma project: a fully serverless-in-spirit (no login, no
database, no persistent storage) web application that hides AES-256
encrypted messages inside PNG/BMP images using manually implemented LSB
(Least Significant Bit) steganography.

---

## Table of Contents

1. [Features](#features)
2. [Project Structure](#project-structure)
3. [Installation Guide](#installation-guide)
4. [System Architecture](#system-architecture)
5. [Data Flow Diagram](#data-flow-diagram)
6. [Sequence Diagrams](#sequence-diagrams)
7. [Class Diagram](#class-diagram)
8. [API Documentation](#api-documentation)
9. [Steganographic Payload Format](#steganographic-payload-format)
10. [Security Notes](#security-notes)
11. [User Manual](#user-manual)

---

## Features

- **Hide Secret Message** — upload a PNG/BMP image *or* auto-generate a unique procedural cover image, type a message, set a password, download a stego image.
- **Automatic Image Generation** — generate a unique, attractive abstract cover image (gradient mesh, geometric polygons, fractal bloom, or flow lines) entirely on the server with Pillow/NumPy/OpenCV — no external AI APIs, no internet dependency, nothing saved to disk.
- **Extract Secret Message** — upload a stego image, enter the password, reveal the original message.
- **No accounts, no sessions, no database** — every request is fully self-contained.
- **AES-256-CBC encryption** with PBKDF2-HMAC-SHA256 key derivation and a random salt + IV per message.
- **Manual LSB steganography** implemented from scratch with NumPy, operating on the R/G/B channels.
- **Premium responsive UI** — glassmorphism, dark/light mode, drag & drop, progress indicators, toasts.

---

## Project Structure

```
Secure-Steganography-Web/
├── README.md
├── docs/
│   └── (this documentation set)
└── backend/
    ├── app.py                 # Flask application factory & page routes
    ├── routes.py               # REST API blueprint (/api/*)
    ├── encryption.py           # AES-256-CBC + PBKDF2 key derivation
    ├── steganography.py        # Manual LSB embed/extract + payload framing
    ├── image_generator.py      # Procedural cover-image generation (no external APIs)
    ├── utils.py                 # File & input validation (Pillow + OpenCV)
    ├── config.py                # Central configuration constants
    ├── requirements.txt
    ├── static/
    │   ├── css/style.css        # Design system (glassmorphism, themes)
    │   ├── js/main.js           # Shared: theme toggle, toasts, ripples
    │   ├── js/hide.js           # Hide-page logic
    │   ├── js/extract.js        # Extract-page logic
    │   └── images/
    └── templates/
        ├── _base.html           # Shared layout, nav, footer
        ├── index.html           # Home page
        ├── hide.html            # Hide Secret Message module
        ├── extract.html         # Extract Secret Message module
        ├── about.html           # About Project page
        └── help.html            # Help / User Guide page
```

---

## Installation Guide

**Requirements:** Python 3.10+

```bash
cd Secure-Steganography-Web/backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

The app starts at `http://localhost:5000`. No environment variables,
database setup, or migrations are required.

---

## System Architecture

```mermaid
flowchart LR
    subgraph Browser
        UI[HTML/CSS/JS Frontend]
    end

    subgraph Flask Backend
        Routes[routes.py — REST API]
        Enc[encryption.py — AES-256-CBC]
        Steg[steganography.py — LSB embed/extract]
        Utils[utils.py — validation]
    end

    UI -- multipart/form-data --> Routes
    Routes --> Utils
    Routes --> Enc
    Routes --> Steg
    Routes -- PNG / JSON response --> UI
```

There is no database and no filesystem persistence layer — every arrow
above exists only for the lifetime of a single HTTP request.

---

## Data Flow Diagram

```mermaid
flowchart TD
    A[User uploads image + message + password] --> B[Validate image, message, password]
    B --> C[Derive AES-256 key via PBKDF2 + random salt]
    C --> D[Encrypt message: AES-256-CBC + random IV]
    D --> E[Build payload: MAGIC + salt + IV + verify_hash + ciphertext + END]
    E --> F[Embed payload bits into image LSBs]
    F --> G[Return stego PNG to browser]

    H[User uploads stego image + password] --> I[Read LSBs -> raw payload]
    I --> J[Parse payload fields]
    J --> K[Derive key from password + embedded salt]
    K --> L{Verification hash matches?}
    L -- No --> M[Return 'Incorrect Password']
    L -- Yes --> N[Decrypt ciphertext with IV]
    N --> O[Return plaintext message to browser]
```

---

## Sequence Diagrams

### Hide Message

```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend (hide.js)
    participant A as Flask API (/api/hide)
    participant E as encryption.py
    participant S as steganography.py

    U->>F: Select image, type message, set password
    F->>A: POST /api/hide (multipart form)
    A->>A: validate_image_file / validate_message / validate_password
    A->>E: encrypt_message(message, password)
    E-->>A: ciphertext, salt, iv, verify_hash
    A->>S: build_payload(...)
    S-->>A: binary payload
    A->>S: embed_payload(image, payload)
    S-->>A: stego image (in memory)
    A-->>F: 200 OK, image/png stream
    F-->>U: Preview + Download + Share
```

### Extract Message

```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend (extract.js)
    participant A as Flask API (/api/extract)
    participant S as steganography.py
    participant E as encryption.py

    U->>F: Select stego image, enter password
    F->>A: POST /api/extract (multipart form)
    A->>A: validate_image_file / validate_password
    A->>S: extract_payload(image)
    S-->>A: raw payload bytes
    A->>S: parse_payload(payload)
    S-->>A: salt, iv, verify_hash, ciphertext
    A->>E: decrypt_message(...)
    alt password correct
        E-->>A: plaintext message
        A-->>F: 200 OK { message }
    else password incorrect
        E-->>A: raises EncryptionError("Incorrect Password")
        A-->>F: 401 { error: "Incorrect Password" }
    end
    F-->>U: Show message or error
```

---

## Class Diagram

```mermaid
classDiagram
    class Config {
        +SECRET_KEY
        +ALLOWED_EXTENSIONS
        +PBKDF2_ITERATIONS
        +SALT_SIZE
        +IV_SIZE
        +MAGIC_HEADER
        +END_MARKER
    }

    class EncryptionError
    class SteganographyError
    class ValidationError

    class encryption_module {
        +derive_key(password, salt) bytes
        +generate_verification_hash(key, salt) bytes
        +encrypt_message(message, password) dict
        +decrypt_message(ciphertext, salt, iv, verify_hash, password) str
    }

    class steganography_module {
        +build_payload(ciphertext, salt, iv, verify_hash) bytes
        +parse_payload(payload) dict
        +embed_payload(image, payload) Image
        +extract_payload(image) bytes
        +get_image_capacity_bytes(image) int
    }

    class utils_module {
        +validate_image_file(file_storage) Image
        +validate_password(password) None
        +validate_message(message) None
    }

    class routes_module {
        +api_encrypt()
        +api_decrypt()
        +api_hide()
        +api_extract()
    }

    routes_module --> encryption_module
    routes_module --> steganography_module
    routes_module --> utils_module
    encryption_module --> EncryptionError
    steganography_module --> SteganographyError
    utils_module --> ValidationError
    encryption_module --> Config
    steganography_module --> Config
```

---

## API Documentation

All endpoints are prefixed with `/api`. There is no authentication on
any endpoint — none is needed since no state is ever persisted.

### `POST /api/encrypt`
Standalone AES utility endpoint (JSON in/out).

**Request body (JSON):**
```json
{ "message": "hello world", "password": "MyPassword1" }
```

**Response (200):**
```json
{
  "success": true,
  "ciphertext": "<base64>",
  "salt": "<base64>",
  "iv": "<base64>",
  "verify_hash": "<base64>"
}
```

### `POST /api/decrypt`
Standalone AES utility endpoint (JSON in/out).

**Request body (JSON):** the fields returned by `/api/encrypt`, plus `password`.

**Response (200):** `{ "success": true, "message": "hello world" }`
**Response (401):** `{ "success": false, "error": "Incorrect Password" }`

### `POST /api/generate-image`
Generates a unique procedural cover image entirely in memory — no external AI image APIs, no cloud services, no disk writes. There is nothing to clean up afterward because nothing is ever persisted.

**Request body (JSON, all fields optional):**
```json
{ "resolution": "square", "style": "random" }
```
- `resolution`: `"square"` (1024×1024, default) or `"widescreen"` (1920×1080)
- `style`: `"random"` (default), `"gradient_mesh"`, `"geometric_polygons"`, `"fractal_bloom"`, or `"flow_lines"`

**Response (200):** binary `image/png` stream
**Response (400/500):** `{ "success": false, "error": "..." }`

The frontend treats the returned image exactly like a manually uploaded file — it is passed straight to `/api/hide` for encryption and embedding.

### `POST /api/hide`
Main pipeline. `multipart/form-data` with fields: `image` (file), `message` (string), `password` (string).

**Response (200):** binary `image/png` stream, `Content-Disposition: attachment; filename=stego_image.png`
**Response (400):** `{ "success": false, "error": "..." }`

### `POST /api/extract`
Main pipeline. `multipart/form-data` with fields: `image` (file), `password` (string).

**Response (200):** `{ "success": true, "message": "..." }`
**Response (400):** validation or corrupted-payload errors
**Response (401):** `{ "success": false, "error": "Incorrect Password" }`

---

## Steganographic Payload Format

```
MAGIC_HEADER   4 bytes   b'STG1'
VERSION        1 byte
SALT           16 bytes  PBKDF2 salt
IV             16 bytes  AES-CBC initialization vector
VERIFY_HASH    32 bytes  SHA-256 password verification data
CIPHERTEXT_LEN 4 bytes   big-endian uint32
CIPHERTEXT     N bytes   AES-256-CBC output (PKCS7 padded)
END_MARKER     8 bytes   b'STEGEND!'
```

This payload is flattened to a bitstream (MSB-first per byte) and written
one bit per Red/Green/Blue channel value, in raster order, replacing only
the least significant bit. The alpha channel, if present, is untouched.

Capacity: `floor(width * height * 3 / 8)` bytes.

---

## Security Notes

- AES-256 in CBC mode with a randomly generated IV per message.
- Keys are derived via PBKDF2-HMAC-SHA256 with 100,000 iterations and a random 16-byte salt — never derived directly from the password.
- Password verification uses a one-way SHA-256 hash compared in constant time (`hmac.compare_digest`), so timing side-channels don't leak information about the correct password.
- No plaintext password, derived key, or message is ever logged, cached, or written to disk.
- Uploaded and generated images exist only in memory (Pillow/NumPy arrays and BytesIO buffers) for the duration of a single request.

## User Manual

See the in-app **Help** page (`/help`) for the full step-by-step user guide and FAQ, and the **About** page (`/about`) for the plain-language explanation of the cryptography and steganography design.
