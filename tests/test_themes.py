from __future__ import annotations

import pytest

from voxgraph.themes import THEME_IDS, get_theme, parse_color, series_color


def test_all_themes_resolve() -> None:
    assert set(THEME_IDS) == {
        "vox-editorial",
        "parchment-atlas",
        "newspaper-print",
        "dark-doc",
    }
    for theme_id in THEME_IDS:
        theme = get_theme(theme_id)
        assert theme.id == theme_id
        assert len(theme.palette) >= 6
        color = series_color(theme, 0)
        assert len(color) == 3


def test_unknown_theme() -> None:
    with pytest.raises(KeyError):
        get_theme("neon-vapor")


def test_parse_color() -> None:
    assert parse_color("#abc") == (170, 187, 204)
    assert parse_color("9B2335") == (155, 35, 53)
    with pytest.raises(ValueError):
        parse_color("nope")
