"""Paper texture, film grain, vignette, and print artifacts."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from voxgraph.themes import Theme


def apply_paper(image: Image.Image, theme: Theme, seed: int) -> Image.Image:
    if not theme.paper:
        return image
    rng = np.random.default_rng(seed)
    arr = np.asarray(image).astype(np.int16)
    noise = rng.integers(-10, 11, size=arr.shape[:2], dtype=np.int16)
    arr[..., 0] = np.clip(arr[..., 0] + noise, 0, 255)
    arr[..., 1] = np.clip(arr[..., 1] + noise, 0, 255)
    arr[..., 2] = np.clip(arr[..., 2] + noise, 0, 255)
    stained = Image.fromarray(arr.astype(np.uint8), mode="RGB")
    overlay = Image.new("RGB", image.size, theme.background_alt)
    mask = Image.new("L", image.size, 0)
    draw = ImageDraw.Draw(mask)
    w, h = image.size
    draw.ellipse((-w * 0.1, -h * 0.15, w * 0.55, h * 0.45), fill=40)
    draw.ellipse((w * 0.45, h * 0.55, w * 1.15, h * 1.2), fill=36)
    mask = mask.filter(ImageFilter.GaussianBlur(radius=max(12, w // 40)))
    return Image.composite(overlay, stained, mask)


def apply_halftone(image: Image.Image, theme: Theme) -> Image.Image:
    if not theme.halftone:
        return image
    w, h = image.size
    dots = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(dots)
    step = max(4, w // 220)
    for y in range(0, h, step):
        offset = (y // step) % 2 * (step // 2)
        for x in range(offset, w, step):
            draw.ellipse((x, y, x + 1, y + 1), fill=28)
    ink = Image.new("RGB", (w, h), theme.ink)
    return Image.composite(ink, image, dots)


def apply_grain(image: Image.Image, amount: float, seed: int) -> Image.Image:
    strength = max(0.0, min(1.0, float(amount)))
    if strength <= 0:
        return image
    rng = np.random.default_rng(seed)
    arr = np.asarray(image).astype(np.int16)
    sigma = 8.0 + 28.0 * strength
    noise = rng.normal(0.0, sigma, size=arr.shape[:2])
    for channel in range(3):
        arr[..., channel] = np.clip(arr[..., channel] + noise, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), mode="RGB")


def apply_vignette(image: Image.Image, amount: float) -> Image.Image:
    strength = max(0.0, min(1.0, float(amount)))
    if strength <= 0:
        return image
    w, h = image.size
    ys, xs = np.ogrid[0:h, 0:w]
    cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
    ny = (ys - cy) / max(cy, 1)
    nx = (xs - cx) / max(cx, 1)
    radius = np.sqrt(nx * nx + ny * ny)
    fade = np.clip((radius - 0.35) / 0.95, 0.0, 1.0) * strength
    arr = np.asarray(image).astype(np.float32)
    arr *= (1.0 - fade)[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def finish_frame(
    image: Image.Image,
    theme: Theme,
    *,
    grain: float,
    seed: int,
) -> Image.Image:
    frame = apply_paper(image, theme, seed)
    frame = apply_halftone(frame, theme)
    frame = apply_vignette(frame, theme.vignette)
    frame = apply_grain(frame, grain, seed + 17)
    return frame
