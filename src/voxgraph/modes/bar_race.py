"""Smooth ranking bar-chart race."""

from __future__ import annotations

from PIL import Image

from voxgraph.canvas import (
    Layout,
    draw_badge,
    draw_footer,
    draw_header,
    fs,
    leader_delta_text,
    muted_track,
    new_canvas,
    rounded_bar,
)
from voxgraph.data import Dataset, format_value
from voxgraph.fonts import fit_text, load_font, text_size
from voxgraph.interpolate import RankAnimator, ranked
from voxgraph.themes import Theme, series_color


def draw_bar_race(
    dataset: Dataset,
    theme: Theme,
    layout: Layout,
    year: float,
    top_n: int,
    animator: RankAnimator | None = None,
    *,
    instant: bool = False,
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

    n = max(len(rows), 1)
    gap = fs(layout, 10)
    area_h = layout.chart_bottom - layout.chart_top
    bar_h = max(fs(layout, 22), int((area_h - gap * (n - 1)) / n))
    label_w = int(layout.width * (0.22 if not layout.portrait else 0.30))
    value_w = int(layout.width * (0.12 if not layout.portrait else 0.16))
    track_left = layout.chart_left + label_w
    track_right = layout.chart_right - value_w
    max_value = max(value for _, value in rows) or 1.0

    y_for_rank = {
        rank: layout.chart_top + rank * (bar_h + gap) for rank in range(n)
    }
    ids = [series.id for series, _ in rows]
    values = {series.id: value for series, value in rows}
    by_id = {series.id: series for series, _ in rows}
    color_index = {series.id: idx for idx, series in enumerate(dataset.series)}

    if animator is None:
        animator = RankAnimator()
        instant = True
    slots = animator.step(ids, values, y_for_rank, instant=instant)

    name_font_size = fs(layout, 22 if not layout.portrait else 24)
    value_font = load_font("sans-bold", fs(layout, 20))
    rank_font = load_font("sans-bold", fs(layout, 16))

    for slot in slots:
        series = by_id[slot.series_id]
        y = slot.y
        color = series_color(theme, color_index.get(series.id, slot.rank), series.color)
        rank_label = f"{slot.rank + 1:02d}"
        draw.text(
            (layout.chart_left, y + bar_h * 0.28),
            rank_label,
            font=rank_font,
            fill=theme.muted,
        )
        name_font, _ = fit_text(
            "sans-bold",
            series.name,
            label_w - fs(layout, 42),
            name_font_size,
            minimum=fs(layout, 12),
        )
        draw.text(
            (layout.chart_left + fs(layout, 36), y + bar_h * 0.22),
            series.name,
            font=name_font,
            fill=theme.ink,
        )
        rounded_bar(
            draw,
            (track_left, y, track_right, y + bar_h),
            muted_track(theme),
            radius=max(4, bar_h // 5),
        )
        width = (track_right - track_left) * (slot.value / max_value)
        rounded_bar(
            draw,
            (track_left, y, track_left + max(bar_h * 0.45, width), y + bar_h),
            color,
            radius=max(4, bar_h // 5),
        )
        value_label = format_value(dataset, slot.value)
        vw, vh = text_size(value_font, value_label)
        draw.text(
            (layout.chart_right - vw, y + (bar_h - vh) / 2 - 1),
            value_label,
            font=value_font,
            fill=theme.ink,
        )

    badge = leader_delta_text(dataset, rows)
    if badge:
        draw_badge(
            draw,
            (layout.margin, layout.chart_bottom + fs(layout, 2)),
            badge,
            theme,
            fs(layout, 15),
        )

    draw_footer(draw, layout, theme, dataset, year)
    return image
