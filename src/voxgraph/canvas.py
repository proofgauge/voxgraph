"""Shared drawing primitives for documentary frames."""

from __future__ import annotations

from dataclasses import dataclass

from PIL import Image, ImageDraw

from voxgraph.colorutil import mix, shade
from voxgraph.data import Dataset, era_at, format_value
from voxgraph.fonts import load_font, text_size
from voxgraph.themes import Theme


@dataclass
class Layout:
    width: int
    height: int
    aspect: str
    margin: int
    font_scale: float
    header_bottom: int
    footer_top: int
    chart_left: int
    chart_right: int
    chart_top: int
    chart_bottom: int

    @property
    def portrait(self) -> bool:
        return self.aspect == "9:16"


def make_layout(width: int, height: int, aspect: str, font_scale: float) -> Layout:
    scale = max(0.6, min(2.0, font_scale))
    margin = int((48 if aspect == "16:9" else 44) * (width / (1920 if aspect == "16:9" else 1080)))
    margin = max(18, margin)
    header_bottom = int(height * (0.20 if aspect == "16:9" else 0.16))
    footer_top = int(height * (0.90 if aspect == "16:9" else 0.92))
    badge_band = max(22, int(28 * scale * (width / (1920 if aspect == "16:9" else 1080))))
    return Layout(
        width=width,
        height=height,
        aspect=aspect,
        margin=margin,
        font_scale=scale,
        header_bottom=header_bottom,
        footer_top=footer_top,
        chart_left=margin,
        chart_right=width - margin,
        chart_top=header_bottom,
        chart_bottom=footer_top - badge_band,
    )


def fs(layout: Layout, size: float) -> int:
    base = layout.width / (1920 if layout.aspect == "16:9" else 1080)
    return max(9, int(round(size * base * layout.font_scale)))


def new_canvas(theme: Theme, width: int, height: int) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (width, height), theme.background)
    draw = ImageDraw.Draw(image)
    # Soft vertical wash so frames do not look like flat slides.
    wash = Image.new("RGB", (width, height), theme.background_alt)
    mask = Image.new("L", (width, height), 0)
    md = ImageDraw.Draw(mask)
    md.rectangle((0, int(height * 0.72), width, height), fill=70)
    image = Image.composite(wash, image, mask)
    draw = ImageDraw.Draw(image)
    return image, draw


def draw_header(
    draw: ImageDraw.ImageDraw,
    layout: Layout,
    theme: Theme,
    dataset: Dataset,
    year: float,
) -> None:
    kicker_font = load_font("sans-bold", fs(layout, 18))
    title_font = load_font("serif-bold" if theme.serif_display else "sans-bold", fs(layout, 52))
    sub_font = load_font("serif-italic", fs(layout, 22))
    year_font = load_font("serif-bold", fs(layout, 78 if not layout.portrait else 86))
    x = layout.margin
    y = int(layout.margin * 0.7)
    kicker_fill = theme.accent if theme.background[0] < 80 else theme.ink
    draw.text((x, y), theme.kicker, font=kicker_font, fill=kicker_fill)
    y += fs(layout, 28)
    draw.line((x, y, layout.width - layout.margin, y), fill=theme.rule, width=max(1, fs(layout, 2)))
    y += fs(layout, 14)
    draw.text((x, y), dataset.title, font=title_font, fill=theme.ink)
    y += fs(layout, 58)
    if dataset.subtitle:
        draw.text((x, y), dataset.subtitle, font=sub_font, fill=theme.muted)
    year_label = f"{int(year + 0.5)}"
    yw, yh = text_size(year_font, year_label)
    draw.text(
        (layout.width - layout.margin - yw, layout.margin * 0.55),
        year_label,
        font=year_font,
        fill=theme.ink,
    )


def draw_footer(
    draw: ImageDraw.ImageDraw,
    layout: Layout,
    theme: Theme,
    dataset: Dataset,
    year: float,
) -> None:
    era = era_at(dataset, year)
    foot = load_font("sans", fs(layout, 16))
    era_font = load_font("sans-bold", fs(layout, 18))
    y = layout.footer_top
    draw.line(
        (layout.margin, y, layout.width - layout.margin, y),
        fill=theme.rule,
        width=max(1, fs(layout, 2)),
    )
    y += fs(layout, 12)
    era_fill = theme.accent if theme.background[0] < 80 else theme.accent_alt
    if era:
        draw.text((layout.margin, y), era.label.upper(), font=era_font, fill=era_fill)
    source = dataset.source or "voxgraph"
    sw, _ = text_size(foot, source)
    draw.text((layout.width - layout.margin - sw, y + 2), source, font=foot, fill=theme.muted)


def rounded_bar(
    draw: ImageDraw.ImageDraw,
    box: tuple[float, float, float, float],
    fill: tuple[int, int, int],
    radius: int,
) -> None:
    x0, y0, x1, y1 = box
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    if x1 - x0 < 1 or y1 - y0 < 1:
        return
    radius = max(0, min(radius, int((y1 - y0) / 2), int((x1 - x0) / 2)))
    draw.rounded_rectangle((x0, y0, x1, y1), radius=radius, fill=fill)
    highlight = shade(fill, 0.18)
    hi_y = y0 + max(2, (y1 - y0) * 0.18)
    draw.rectangle((x0 + radius, y0 + 1, x1 - radius, hi_y), fill=highlight)


def draw_badge(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    theme: Theme,
    font_size: int,
) -> tuple[int, int]:
    font = load_font("sans-bold", font_size)
    tw, th = text_size(font, text)
    pad_x, pad_y = int(font_size * 0.55), int(font_size * 0.32)
    x, y = xy
    box = (x, y, x + tw + pad_x * 2, y + th + pad_y * 2)
    draw.rounded_rectangle(box, radius=int(font_size * 0.35), fill=theme.badge_bg)
    draw.text((x + pad_x, y + pad_y - 1), text, font=font, fill=theme.badge_ink)
    return int(box[2] - box[0]), int(box[3] - box[1])


def wrap_text(text: str, font, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        trial = f"{current} {word}"
        if text_size(font, trial)[0] <= max_width:
            current = trial
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def format_year(year: float) -> str:
    if abs(year - round(year)) < 0.05:
        return str(int(round(year)))
    return f"{year:.1f}"


def leader_delta_text(dataset: Dataset, rows: list) -> str | None:
    if len(rows) < 2:
        return None
    lead = rows[0][1] - rows[1][1]
    if lead <= 0:
        return None
    return f"{rows[0][0].name}  ·  +{format_value(dataset, lead)} ahead"


def muted_track(theme: Theme) -> tuple[int, int, int]:
    return mix(theme.bar_track, theme.background, 0.15)
