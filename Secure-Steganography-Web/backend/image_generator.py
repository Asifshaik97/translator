"""
image_generator.py
-------------------
Procedural cover-image generation. Produces a unique, visually attractive
image on every call using only Pillow, NumPy, and OpenCV — no external
APIs, no cloud services, no internet connection required.

Each call randomly selects one of several generation styles and renders it
with random parameters (palette, layout, seed), so no two generated images
are alike even for the same style. A light noise pass is applied to every
style to guarantee enough natural pixel-value variation for LSB embedding,
without making the image look like plain static.
"""
import io
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from config import Config


class ImageGenerationError(Exception):
    """Raised when procedural image generation fails."""
    pass


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def generate_procedural_image(width: int, height: int, style: str = 'random') -> Image.Image:
    """
    Generate a unique procedural cover image.

    Args:
        width, height: output resolution in pixels.
        style: one of 'gradient_mesh', 'geometric_polygons', 'fractal_bloom',
               'flow_lines', or 'random' to pick one uniformly at random.

    Returns:
        A Pillow Image in RGB mode.
    """
    if width <= 0 or height <= 0:
        raise ImageGenerationError("Width and height must be positive.")
    if width * height > Config.MAX_GENERATED_PIXELS:
        raise ImageGenerationError("Requested resolution is too large.")

    styles = {
        'gradient_mesh': _generate_gradient_mesh,
        'geometric_polygons': _generate_geometric_polygons,
        'fractal_bloom': _generate_fractal_bloom,
        'flow_lines': _generate_flow_lines,
    }

    if style == 'random' or style not in styles:
        style = random.choice(list(styles.keys()))

    image = styles[style](width, height)
    image = _apply_variation_pass(image)
    return image


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _random_palette(n: int = 4):
    """Generate a harmonious random palette by walking around the hue wheel."""
    base_hue = random.random()
    palette = []
    for i in range(n):
        hue = (base_hue + i * random.uniform(0.12, 0.22)) % 1.0
        saturation = random.uniform(0.55, 0.9)
        value = random.uniform(0.55, 0.95)
        palette.append(_hsv_to_rgb(hue, saturation, value))
    return palette


def _hsv_to_rgb(h, s, v):
    i = int(h * 6.0)
    f = h * 6.0 - i
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    i %= 6
    r, g, b = [
        (v, t, p), (q, v, p), (p, v, t),
        (p, q, v), (t, p, v), (v, p, q)
    ][i]
    return (int(r * 255), int(g * 255), int(b * 255))


def _apply_variation_pass(image: Image.Image) -> Image.Image:
    """
    Add a small amount of pixel-level Gaussian noise so every generated
    image has natural variation across all channels (useful headroom for
    LSB embedding and a subtle organic texture), then a very light blur
    to keep it from looking like static.
    """
    arr = np.array(image.convert('RGB')).astype(np.int16)
    noise = np.random.normal(loc=0, scale=4.0, size=arr.shape).astype(np.int16)
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    noisy = Image.fromarray(arr, 'RGB')
    return noisy.filter(ImageFilter.GaussianBlur(radius=0.4))


# ---------------------------------------------------------------------------
# Style 1: Gradient mesh — smooth multi-point color field
# ---------------------------------------------------------------------------

def _generate_gradient_mesh(width: int, height: int) -> Image.Image:
    palette = _random_palette(random.randint(3, 5))
    n_points = len(palette)

    # Random anchor points across the canvas, each carrying one palette color
    anchors = np.array([
        (random.uniform(0, width), random.uniform(0, height)) for _ in range(n_points)
    ])
    colors = np.array(palette, dtype=np.float64)

    yy, xx = np.mgrid[0:height, 0:width]
    coords = np.stack([xx, yy], axis=-1).astype(np.float64)  # (H, W, 2)

    # Inverse-distance weighting between anchors produces a smooth blended field
    result = np.zeros((height, width, 3), dtype=np.float64)
    weight_sum = np.zeros((height, width), dtype=np.float64)

    for (ax, ay), color in zip(anchors, colors):
        dist = np.sqrt((coords[..., 0] - ax) ** 2 + (coords[..., 1] - ay) ** 2) + 1e-3
        weight = 1.0 / (dist ** 1.6)
        result += weight[..., None] * color[None, None, :]
        weight_sum += weight

    result /= weight_sum[..., None]
    arr = np.clip(result, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, 'RGB')


# ---------------------------------------------------------------------------
# Style 2: Geometric / polygon art layered over a gradient backdrop
# ---------------------------------------------------------------------------

def _generate_geometric_polygons(width: int, height: int) -> Image.Image:
    base = _generate_gradient_mesh(width, height)
    draw = ImageDraw.Draw(base, 'RGBA')
    palette = _random_palette(random.randint(3, 6))

    shape_count = random.randint(14, 26)
    for _ in range(shape_count):
        color = random.choice(palette)
        alpha = random.randint(60, 150)
        fill = (*color, alpha)

        shape_type = random.choice(['polygon', 'circle', 'triangle'])
        cx = random.uniform(0, width)
        cy = random.uniform(0, height)
        size = random.uniform(min(width, height) * 0.05, min(width, height) * 0.28)

        if shape_type == 'circle':
            draw.ellipse([cx - size, cy - size, cx + size, cy + size], fill=fill)
        elif shape_type == 'triangle':
            pts = _regular_polygon_points(cx, cy, size, 3, random.uniform(0, 360))
            draw.polygon(pts, fill=fill)
        else:
            sides = random.randint(4, 7)
            pts = _regular_polygon_points(cx, cy, size, sides, random.uniform(0, 360))
            draw.polygon(pts, fill=fill)

    return base


def _regular_polygon_points(cx, cy, radius, sides, rotation_deg):
    points = []
    for i in range(sides):
        angle = math.radians(rotation_deg + (360.0 / sides) * i)
        points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return points


# ---------------------------------------------------------------------------
# Style 3: Fractal bloom — recursive circle-packing bloom pattern
# ---------------------------------------------------------------------------

def _generate_fractal_bloom(width: int, height: int) -> Image.Image:
    palette = _random_palette(random.randint(4, 6))
    background = palette[0]
    image = Image.new('RGB', (width, height), background)
    draw = ImageDraw.Draw(image, 'RGBA')

    cx, cy = width / 2 + random.uniform(-width * 0.15, width * 0.15), \
        height / 2 + random.uniform(-height * 0.15, height * 0.15)
    max_radius = min(width, height) * random.uniform(0.32, 0.46)

    def draw_bloom(x, y, radius, depth):
        if depth <= 0 or radius < 4:
            return
        color = random.choice(palette)
        alpha = random.randint(50, 120)
        draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=(*color, alpha))

        n_children = random.randint(3, 5)
        for i in range(n_children):
            angle = (2 * math.pi / n_children) * i + random.uniform(-0.3, 0.3)
            child_radius = radius * random.uniform(0.42, 0.58)
            distance = radius * random.uniform(0.75, 1.05)
            child_x = x + distance * math.cos(angle)
            child_y = y + distance * math.sin(angle)
            draw_bloom(child_x, child_y, child_radius, depth - 1)

    draw_bloom(cx, cy, max_radius, depth=4)
    return image


# ---------------------------------------------------------------------------
# Style 4: Flow lines — organic curved-line field over a gradient
# ---------------------------------------------------------------------------

def _generate_flow_lines(width: int, height: int) -> Image.Image:
    base = _generate_gradient_mesh(width, height)
    draw = ImageDraw.Draw(base, 'RGBA')
    palette = _random_palette(random.randint(3, 5))

    line_count = random.randint(40, 70)
    field_freq_x = random.uniform(1.5, 3.5) / width
    field_freq_y = random.uniform(1.5, 3.5) / height
    phase = random.uniform(0, math.tau)

    for _ in range(line_count):
        color = random.choice(palette)
        alpha = random.randint(70, 160)
        x = random.uniform(0, width)
        y = random.uniform(0, height)
        points = [(x, y)]

        steps = random.randint(40, 90)
        step_len = min(width, height) * 0.012

        for _ in range(steps):
            angle = math.sin(x * field_freq_x + phase) * math.pi + \
                math.cos(y * field_freq_y + phase) * math.pi
            x += step_len * math.cos(angle)
            y += step_len * math.sin(angle)
            if x < -50 or x > width + 50 or y < -50 or y > height + 50:
                break
            points.append((x, y))

        if len(points) > 1:
            draw.line(points, fill=(*color, alpha), width=random.randint(1, 3))

    return base


# ---------------------------------------------------------------------------
# Serialization helper
# ---------------------------------------------------------------------------

def image_to_png_bytes(image: Image.Image) -> bytes:
    """Serialize a Pillow Image to PNG bytes entirely in memory."""
    buffer = io.BytesIO()
    image.save(buffer, format='PNG', optimize=True)
    return buffer.getvalue()
