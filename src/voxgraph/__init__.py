"""voxgraph — historical data and documentary infographic video engine."""

from voxgraph.data import Dataset, load_dataset
from voxgraph.presets import PRESET_IDS, load_preset
from voxgraph.render import render_sequence, render_still
from voxgraph.themes import THEME_IDS, get_theme

__version__ = "1.0.0"
__all__ = [
    "Dataset",
    "PRESET_IDS",
    "THEME_IDS",
    "__version__",
    "get_theme",
    "load_dataset",
    "load_preset",
    "render_sequence",
    "render_still",
]
