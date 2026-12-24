"""Animated historical line chart with milestone callouts."""

from __future__ import annotations

from PIL import Image

from voxgraph.canvas import (
    Layout,
    draw_footer,
    draw_header,
    fs,
    new_canvas,
    wrap_text,
)
from voxgraph.data import Dataset
from voxgraph.fonts import load_font, text_size
from voxgraph.interpolate import snapshot, value_at
from voxgraph.themes import Theme, series_color


def _nice_max(value: float) -> float:
    if value <= 0:
        return 1.0
    magnitude = 10 ** int(len(str(int(value))) - 1) if value >= 1 else 0.1
    for step in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        candidate = step * magnitude
        if candidate >= value:
            return float(candidate)
    return float(value * 1.1)


def draw_line_race(
    dataset: Dataset,
    theme: Theme,
    layout: Layout,
    year: float,
    top_n: int,
) -> Image.Image:
    image, draw = new_canvas(theme, layout.width, layout.height)
    draw_header(draw, layout, theme, dataset, year)

    lo, hi = dataset.span()
    live = snapshot(dataset, year)[: max(1, top_n)]
    # Keep historically important series even if they later drop out of the top-n,
    # but never draw more than top_n + 2 traces.
    chosen_ids = [series.id for series, _ in live]
    series_lookup = dataset.series_by_id()
    traces = [series_lookup[sid] for sid in chosen_ids if sid in series_lookup]
    if not traces:
        traces = dataset.series[:top_n]

    axis_font = load_font("sans", fs(layout, 14))
    max_seen = 0.0
    samples = 80
    for series in traces:
        for i in range(samples + 1):
            t = lo + (hi - lo) * (i / samples)
            if t > year:
                break
            value = value_at(series, t, hold_last=dataset.hold_last)
            if value:
                max_seen = max(max_seen, value)
    y_max = _nice_max(max_seen * 1.08 if max_seen else 1.0)

    def axis_tick(value: float) -> str:
        try:
            return dataset.value_format.format(value)
        except (ValueError, KeyError):
            return f"{value:.1f}"

    tick_w = max(text_size(axis_font, axis_tick(y_max * (i / 4)))[0] for i in range(5))
    left = layout.chart_left + tick_w + fs(layout, 16)
    right = layout.chart_right - fs(layout, 18)
    top = layout.chart_top + fs(layout, 28)
    bottom = layout.chart_bottom - fs(layout, 36)
    plot_w = max(10, right - left)
    plot_h = max(10, bottom - top)

    grid_w = max(1, fs(layout, 1))
    if dataset.unit:
        draw.text(
            (layout.chart_left, top - fs(layout, 22)),
            dataset.unit,
            font=axis_font,
            fill=theme.muted,
        )
    for i in range(5):
        gy = bottom - plot_h * (i / 4)
        draw.line((left, gy, right, gy), fill=theme.grid, width=grid_w)
        label = axis_tick(y_max * (i / 4))
        tw, th = text_size(axis_font, label)
        draw.text((left - tw - fs(layout, 8), gy - th / 2), label, font=axis_font, fill=theme.muted)

    year_ticks = 6 if not layout.portrait else 4
    for i in range(year_ticks + 1):
        t = lo + (hi - lo) * (i / year_ticks)
        gx = left + plot_w * (i / year_ticks)
        draw.line((gx, top, gx, bottom), fill=theme.grid, width=grid_w)
        label = str(int(round(t)))
        tw, _ = text_size(axis_font, label)
        draw.text((gx - tw / 2, bottom + fs(layout, 8)), label, font=axis_font, fill=theme.muted)

    def xy(t: float, value: float) -> tuple[float, float]:
        x = left + plot_w * ((t - lo) / max(hi - lo, 1e-6))
        y = bottom - plot_h * (value / y_max)
        return x, y

    color_index = {series.id: idx for idx, series in enumerate(dataset.series)}
    legend_font = load_font("sans-bold", fs(layout, 15))
    cursor_x = left + plot_w * ((year - lo) / max(hi - lo, 1e-6))
    draw.line((cursor_x, top, cursor_x, bottom), fill=theme.accent, width=max(2, fs(layout, 2)))

    for series in traces:
        color = series_color(theme, color_index.get(series.id, 0), series.color)
        points: list[tuple[float, float]] = []
        steps = max(24, int(plot_w / 6))
        for i in range(steps + 1):
            t = lo + (min(year, hi) - lo) * (i / steps)
            value = value_at(series, t, hold_last=dataset.hold_last)
            if value is None:
                if len(points) >= 2:
                    draw.line(points, fill=color, width=max(2, fs(layout, 3)))
                points = []
                continue
            points.append(xy(t, value))
        if len(points) >= 2:
            draw.line(points, fill=color, width=max(2, fs(layout, 3)))
        current = value_at(series, year, hold_last=dataset.hold_last)
        if current:
            cx, cy = xy(year, current)
            r = fs(layout, 6)
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color, outline=theme.background)

    # Legend sits in the header band so it never collides with the y-axis.
    lx = left
    ly = layout.chart_top - fs(layout, 2)
    for series in traces[: min(6, len(traces))]:
        color = series_color(theme, color_index.get(series.id, 0), series.color)
        draw.rectangle((lx, ly + 4, lx + fs(layout, 14), ly + fs(layout, 14)), fill=color)
        draw.text((lx + fs(layout, 18), ly), series.name, font=legend_font, fill=theme.ink)
        lx += text_size(legend_font, series.name)[0] + fs(layout, 36)
        if lx > right - fs(layout, 80):
            break

    # Milestone callouts stack in the upper-left of the plot, clear of late-series peaks.
    call_font = load_font("sans", fs(layout, 16))
    shown = 0
    for milestone in reversed(dataset.milestones):
        if milestone.year > year + 1e-6:
            continue
        mx = left + plot_w * ((milestone.year - lo) / max(hi - lo, 1e-6))
        draw.line((mx, top, mx, bottom), fill=theme.accent_alt, width=1)
        max_box = min(int(layout.width * 0.34), right - left - fs(layout, 24))
        lines = wrap_text(milestone.label, call_font, max_box - fs(layout, 28))
        box_w = min(
            max_box,
            max(text_size(call_font, line)[0] for line in lines) + fs(layout, 28),
        )
        box_h = len(lines) * fs(layout, 18) + fs(layout, 12)
        bx = left + fs(layout, 10)
        by = top + fs(layout, 10) + shown * (box_h + fs(layout, 8))
        draw.rounded_rectangle(
            (bx, by, bx + box_w, by + box_h),
            radius=fs(layout, 6),
            fill=theme.panel,
            outline=theme.rule,
        )
        for i, line in enumerate(lines):
            draw.text(
                (bx + fs(layout, 8), by + fs(layout, 6) + i * fs(layout, 18)),
                line,
                font=call_font,
                fill=theme.ink,
            )
        shown += 1
        if shown >= (2 if layout.portrait else 3):
            break

    draw_footer(draw, layout, theme, dataset, year)
    return image
