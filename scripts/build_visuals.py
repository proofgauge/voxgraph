#!/usr/bin/env python3
"""Generate committed README proof sheet and demo GIF."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from voxgraph.fonts import load_font
from voxgraph.options import RenderOptions
from voxgraph.render import render_sequence, render_still

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def _tile(options: RenderOptions, year: float, size: tuple[int, int]) -> Image.Image:
    image = render_still(options, year=year)
    return image.resize(size, Image.Resampling.LANCZOS)


def build_proof_sheet() -> Path:
    DOCS.mkdir(parents=True, exist_ok=True)
    tiles = [
        _tile(
            RenderOptions(
                preset="empires-area",
                mode="bar-race",
                theme="vox-editorial",
                width=960,
                height=540,
                grain=0.08,
                top_n=7,
            ),
            1920,
            (640, 360),
        ),
        _tile(
            RenderOptions(
                preset="world-cities",
                mode="line-race",
                theme="dark-doc",
                width=960,
                height=540,
                grain=0.08,
                top_n=6,
            ),
            1975,
            (640, 360),
        ),
        _tile(
            RenderOptions(
                preset="fleet-strength",
                mode="pictogram",
                theme="vox-editorial",
                width=960,
                height=540,
                grain=0.08,
                top_n=7,
            ),
            1944,
            (640, 360),
        ),
        _tile(
            RenderOptions(
                preset="empires-area",
                mode="bar-race",
                theme="parchment-atlas",
                width=960,
                height=540,
                grain=0.08,
                top_n=7,
            ),
            1800,
            (640, 360),
        ),
        _tile(
            RenderOptions(
                preset="world-cities",
                mode="bar-race",
                theme="newspaper-print",
                width=960,
                height=540,
                grain=0.08,
                top_n=7,
            ),
            1900,
            (640, 360),
        ),
        _tile(
            RenderOptions(
                preset="fleet-strength",
                mode="bar-race",
                theme="dark-doc",
                width=960,
                height=540,
                grain=0.08,
                top_n=7,
            ),
            1944,
            (640, 360),
        ),
    ]
    sheet_w, sheet_h = 1960, 860
    sheet = Image.new("RGB", (sheet_w, sheet_h), (12, 13, 16))
    draw = ImageDraw.Draw(sheet)
    title = load_font("serif-bold", 36)
    sub = load_font("sans", 16)
    draw.text((28, 18), "VOXGRAPH  ·  PROOF SHEET", font=title, fill=(236, 230, 218))
    draw.text(
        (28, 60),
        "bar-race  ·  line-race  ·  pictogram  ·  four documentary themes",
        font=sub,
        fill=(168, 160, 146),
    )
    positions = [
        (20, 96),
        (670, 96),
        (1320, 96),
        (20, 476),
        (670, 476),
        (1320, 476),
    ]
    for tile, pos in zip(tiles, positions, strict=True):
        sheet.paste(tile, pos)
    path = DOCS / "proof-sheet.png"
    sheet.save(path, format="PNG", optimize=True)
    if path.stat().st_size > 1_200_000:
        quantized = sheet.convert("P", palette=Image.Palette.ADAPTIVE, colors=192)
        quantized.save(path, format="PNG", optimize=True)
    return path


def build_demo_gif() -> Path:
    DOCS.mkdir(parents=True, exist_ok=True)
    options = RenderOptions(
        preset="empires-area",
        mode="bar-race",
        theme="vox-editorial",
        aspect="16:9",
        top_n=7,
        fps=8,
        duration=5.0,
        grain=0.0,
        width=720,
        height=405,
    )
    gif_path = DOCS / "demo.gif"
    with tempfile.TemporaryDirectory(prefix="voxgraph-demo-") as tmp:
        frames = Path(tmp)
        for index, _year, image in render_sequence(options):
            image.save(frames / f"frame_{index:05d}.png")
        palette = frames / "palette.png"
        pattern = str(frames / "frame_%05d.png")
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-framerate",
                str(options.fps),
                "-i",
                pattern,
                "-vf",
                "palettegen=stats_mode=diff:max_colors=128",
                str(palette),
            ],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-framerate",
                str(options.fps),
                "-i",
                pattern,
                "-i",
                str(palette),
                "-lavfi",
                "paletteuse=dither=none",
                str(gif_path),
            ],
            check=True,
            capture_output=True,
        )
    colors = 40
    width = 500
    while gif_path.stat().st_size > 1_500_000 and colors >= 24:
        smaller = gif_path.with_suffix(".small.gif")
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(gif_path),
                "-vf",
                (
                    f"fps=6,scale={width}:-1:flags=lanczos,"
                    f"split[s0][s1];[s0]palettegen=max_colors={colors}[p];"
                    "[s1][p]paletteuse=dither=none"
                ),
                str(smaller),
            ],
            check=True,
            capture_output=True,
        )
        smaller.replace(gif_path)
        colors -= 16
        width = max(480, width - 40)
    return gif_path


def main() -> None:
    proof = build_proof_sheet()
    demo = build_demo_gif()
    print(f"{proof}  {proof.stat().st_size} bytes")
    print(f"{demo}  {demo.stat().st_size} bytes")


if __name__ == "__main__":
    main()
