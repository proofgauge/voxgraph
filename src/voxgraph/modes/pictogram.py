"""Iconic unit-grid scale comparison."""

from __future__ import annotations

import math

from PIL import Image, ImageDraw

from voxgraph.canvas import Layout, draw_footer, draw_header, fs, new_canvas
from voxgraph.data import Dataset, format_value
from voxgraph.fonts import fit_text, load_font, text_size
from voxgraph.interpolate import ranked
from voxgraph.themes import Theme, series_color


def _nice_unit(max_value: float, target_icons: int = 24) -> float:
    if max_value <= 0:
        return 1.0
    raw = max_value / max(target_icons, 1)
    magnitude = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1.0
    for step in (1.0, 2.0, 2.5, 5.0, 10.0):
        unit = step * magnitude
        if unit >= raw:
            return unit
    return 10.0 * magnitude


def _draw_person(draw: ImageDraw.ImageDraw, x: float, y: float, s: float, fill) -> None:
    head = s * 0.28
    draw.ellipse((x + s * 0.36, y, x + s * 0.64, y + head), fill=fill)
    draw.rounded_rectangle(
        (x + s * 0.28, y + head * 0.9, x + s * 0.72, y + s * 0.72),
        radius=s * 0.12,
        fill=fill,
    )
    draw.rectangle((x + s * 0.32, y + s * 0.70, x + s * 0.46, y + s), fill=fill)
    draw.rectangle((x + s * 0.54, y + s * 0.70, x + s * 0.68, y + s), fill=fill)


def _draw_ship(draw: ImageDraw.ImageDraw, x: float, y: float, s: float, fill) -> None:
    hull = [
        (x + s * 0.08, y + s * 0.62),
        (x + s * 0.92, y + s * 0.62),
        (x + s * 0.78, y + s * 0.88),
        (x + s * 0.22, y + s * 0.88),
    ]
    draw.polygon(hull, fill=fill)
    draw.rectangle((x + s * 0.42, y + s * 0.22, x + s * 0.50, y + s * 0.62), fill=fill)
    draw.polygon(
        [(x + s * 0.50, y + s * 0.24), (x + s * 0.78, y + s * 0.40), (x + s * 0.50, y + s * 0.52)],
        fill=fill,
    )


def _draw_square(draw: ImageDraw.ImageDraw, x: float, y: float, s: float, fill) -> None:
    inset = s * 0.12
    draw.rounded_rectangle(
        (x + inset, y + inset, x + s - inset, y + s - inset),
        radius=s * 0.12,
        fill=fill,
    )


def _glyph(draw: ImageDraw.ImageDraw, kind: str, x: float, y: float, s: float, fill) -> None:
    if kind == "person":
        _draw_person(draw, x, y, s, fill)
    elif kind == "ship":
        _draw_ship(draw, x, y, s, fill)
    else:
        _draw_square(draw, x, y, s, fill)


def draw_pictogram(
    dataset: Dataset,
    theme: Theme,
    layout: Layout,
    year: float,
    top_n: int,
) -> Image.Image:
    image, draw = new_canvas(theme, layout.width, layout.height)
    draw_header(draw, layout, theme, dataset, year)
    rows = ranked(dataset, year, top_n)
    if not rows:
        empty = load_font("serif-italic", fs(layout, 28))
        draw.text(
            (layout.margin, layout.chart_top + fs(layout, 40)),
            "No ranked observations for this year.",
            font=empty,
            fill=theme.muted,
        )
        draw_footer(draw, layout, theme, dataset, year)
        return image

    max_value = max(value for _, value in rows)
    unit = dataset.pictogram_unit or _nice_unit(max_value)
    glyph = dataset.pictogram_glyph or "unit"
    n = len(rows)
    area_h = layout.chart_bottom - layout.chart_top - fs(layout, 28)
    row_h = area_h / n
    label_w = int(layout.width * (0.22 if not layout.portrait else 0.28))
    color_index = {series.id: idx for idx, series in enumerate(dataset.series)}
    caption = load_font("sans", fs(layout, 16))
    value_font = load_font("sans-bold", fs(layout, 18))
    unit_caption = f"Each mark = {format_value(dataset, unit)}"
    draw.text(
        (layout.margin, layout.chart_top - fs(layout, 4)),
        unit_caption,
        font=caption,
        fill=theme.muted,
    )

    for idx, (series, value) in enumerate(rows):
        y = layout.chart_top + fs(layout, 22) + idx * row_h
        color = series_color(theme, color_index.get(series.id, idx), series.color)
        name_font, _ = fit_text(
            "sans-bold",
            series.name,
            label_w - fs(layout, 8),
            fs(layout, 20),
            fs(layout, 12),
        )
        draw.text(
            (layout.chart_left, y + row_h * 0.28),
            series.name,
            font=name_font,
            fill=theme.ink,
        )
        count = value / unit
        full = int(math.floor(count + 1e-9))
        frac = count - full
        x0 = layout.chart_left + label_w
        max_x = layout.chart_right - fs(layout, 110)
        avail_w = max(20.0, max_x - x0)
        icon = max(9.0, min(row_h * 0.42, fs(layout, 22)))
        gap = icon * 0.16
        per_row = max(1, int(avail_w // (icon + gap)))
        needed = full + (1 if frac > 0.08 else 0)
        rows_needed = max(1, math.ceil(needed / per_row))
        while rows_needed * (icon + gap * 0.4) > row_h * 0.86 and icon > 8:
            icon -= 1
            gap = icon * 0.16
            per_row = max(1, int(avail_w // (icon + gap)))
            rows_needed = max(1, math.ceil(needed / per_row))
        faded = tuple(int(c * 0.45 + theme.background[i] * 0.55) for i, c in enumerate(color))
        total = full + (1 if frac > 0.08 else 0)
        for k in range(total):
            col = k % per_row
            row = k // per_row
            gx = x0 + col * (icon + gap)
            gy = y + fs(layout, 4) + row * (icon + gap * 0.35)
            fill = color if k < full else faded
            _glyph(draw, glyph, gx, gy, icon, fill)
        label = format_value(dataset, value)
        tw, th = text_size(value_font, label)
        draw.text(
            (layout.chart_right - tw, y + row_h * 0.28),
            label,
            font=value_font,
            fill=theme.ink,
        )

    draw_footer(draw, layout, theme, dataset, year)
    return image
