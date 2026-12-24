from __future__ import annotations

from voxgraph.options import RenderOptions
from voxgraph.render import preview_png_bytes, render_sequence, render_still
from voxgraph.themes import THEME_IDS


def test_still_all_modes(tiny_options: RenderOptions) -> None:
    for mode in ("bar-race", "line-race", "pictogram"):
        options = tiny_options.copy(mode=mode, year=1914)
        image = render_still(options, year=1914)
        assert image.size == (480, 270)
        assert image.mode == "RGB"


def test_still_all_themes_and_portrait(tiny_options: RenderOptions) -> None:
    for theme in THEME_IDS:
        image = render_still(tiny_options.copy(theme=theme), year=1800)
        assert image.size == (480, 270)
    portrait = tiny_options.copy(aspect="9:16", width=270, height=480, mode="pictogram")
    image = render_still(portrait, year=1900)
    assert image.size == (270, 480)


def test_sequence_and_preview_bytes(tiny_options: RenderOptions) -> None:
    frames = list(render_sequence(tiny_options))
    assert len(frames) == 3
    assert frames[0][1] < frames[-1][1]
    png = preview_png_bytes(tiny_options, year=1920)
    assert png.startswith(b"\x89PNG")


def test_other_presets(tiny_options: RenderOptions) -> None:
    cities = render_still(tiny_options.copy(preset="world-cities", mode="line-race"), year=1900)
    fleet = render_still(tiny_options.copy(preset="fleet-strength", mode="pictogram"), year=1944)
    assert cities.size == fleet.size == (480, 270)
