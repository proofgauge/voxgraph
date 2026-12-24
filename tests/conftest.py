from __future__ import annotations

from pathlib import Path

import pytest

from voxgraph.options import RenderOptions

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


@pytest.fixture
def tiny_options() -> RenderOptions:
    return RenderOptions(
        preset="empires-area",
        mode="bar-race",
        theme="vox-editorial",
        aspect="16:9",
        top_n=6,
        fps=6,
        duration=0.5,
        font_scale=1.0,
        grain=0.05,
        width=480,
        height=270,
        output="out.mp4",
    )
