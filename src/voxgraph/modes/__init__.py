"""Render modes."""

from voxgraph.modes.bar_race import draw_bar_race
from voxgraph.modes.line_race import draw_line_race
from voxgraph.modes.pictogram import draw_pictogram

MODES = ("bar-race", "line-race", "pictogram")

__all__ = ["MODES", "draw_bar_race", "draw_line_race", "draw_pictogram"]
