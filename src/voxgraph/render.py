"""Frame rendering orchestration."""

from __future__ import annotations

from collections.abc import Iterator

from PIL import Image

from voxgraph.canvas import make_layout
from voxgraph.data import Dataset
from voxgraph.grain import finish_frame
from voxgraph.interpolate import RankAnimator, frame_count, year_at_progress
from voxgraph.modes.bar_race import draw_bar_race
from voxgraph.modes.line_race import draw_line_race
from voxgraph.modes.pictogram import draw_pictogram
from voxgraph.options import RenderOptions, aspect_size, load_options_dataset, resolve_grain
from voxgraph.themes import get_theme


def _draw_mode(
    dataset: Dataset,
    options: RenderOptions,
    year: float,
    animator: RankAnimator | None,
    *,
    instant: bool,
) -> Image.Image:
    theme = get_theme(options.theme)
    width, height = aspect_size(options.aspect, options.width, options.height)
    layout = make_layout(width, height, options.aspect, options.font_scale)
    if options.mode == "bar-race":
        image = draw_bar_race(
            dataset,
            theme,
            layout,
            year,
            options.top_n,
            animator,
            instant=instant,
        )
    elif options.mode == "line-race":
        image = draw_line_race(dataset, theme, layout, year, options.top_n)
    elif options.mode == "pictogram":
        image = draw_pictogram(dataset, theme, layout, year, options.top_n)
    else:
        raise ValueError(f"Unknown mode '{options.mode}'")
    seed = int(round(year * 100)) + width * 13 + height
    return finish_frame(image, theme, grain=resolve_grain(options), seed=seed)


def render_still(
    options: RenderOptions,
    *,
    dataset: Dataset | None = None,
    year: float | None = None,
) -> Image.Image:
    data = dataset or load_options_dataset(options)
    if year is None:
        if options.year is not None:
            year = float(options.year)
        else:
            _, year = data.span()
    animator = RankAnimator()
    return _draw_mode(data, options, float(year), animator, instant=True)


def render_sequence(
    options: RenderOptions,
    *,
    dataset: Dataset | None = None,
) -> Iterator[tuple[int, float, Image.Image]]:
    data = dataset or load_options_dataset(options)
    total = frame_count(options.duration, options.fps)
    animator = RankAnimator()
    for index in range(total):
        progress = 0.0 if total == 1 else index / (total - 1)
        year = year_at_progress(data, progress)
        image = _draw_mode(data, options, year, animator, instant=False)
        yield index, year, image


def preview_png_bytes(options: RenderOptions, year: float | None = None) -> bytes:
    from io import BytesIO

    image = render_still(options, year=year)
    # Studio previews stay lighter than master frames.
    if image.width > 1280:
        ratio = 1280 / image.width
        image = image.resize((1280, int(image.height * ratio)), Image.Resampling.LANCZOS)
    buf = BytesIO()
    image.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
