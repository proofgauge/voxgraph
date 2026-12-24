"""Small color helpers."""

from __future__ import annotations


def clamp_byte(value: float) -> int:
    return max(0, min(255, int(round(value))))


def mix(
    a: tuple[int, int, int],
    b: tuple[int, int, int],
    t: float,
) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        clamp_byte(a[0] + (b[0] - a[0]) * t),
        clamp_byte(a[1] + (b[1] - a[1]) * t),
        clamp_byte(a[2] + (b[2] - a[2]) * t),
    )


def with_alpha(color: tuple[int, int, int], alpha: int) -> tuple[int, int, int, int]:
    return color[0], color[1], color[2], max(0, min(255, alpha))


def shade(color: tuple[int, int, int], amount: float) -> tuple[int, int, int]:
    if amount >= 0:
        return mix(color, (255, 255, 255), amount)
    return mix(color, (0, 0, 0), -amount)
