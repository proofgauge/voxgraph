from __future__ import annotations

from pathlib import Path

from voxgraph.export import export_render, write_frames
from voxgraph.html_preview import write_preview_html
from voxgraph.options import RenderOptions
from voxgraph.presets import load_preset
from voxgraph.srt import build_srt


def test_png_frames_mp4_gif_and_srt(tmp_path: Path, tiny_options: RenderOptions) -> None:
    frames_dir = tmp_path / "frames"
    options = tiny_options.copy(
        output=str(tmp_path / "clip.mp4"),
        frames_dir=str(frames_dir),
        export_srt=True,
        duration=0.5,
        fps=6,
    )
    written = write_frames(options, frames_dir)
    assert len(written) == 3
    assert written[0].read_bytes().startswith(b"\x89PNG")

    mp4 = export_render(options)
    assert mp4.exists() and mp4.stat().st_size > 1000
    srt = tmp_path / "clip.srt"
    assert srt.exists()
    text = srt.read_text(encoding="utf-8")
    assert "-->" in text

    gif_opts = options.copy(output=str(tmp_path / "clip.gif"), export_srt=False, frames_dir=None)
    gif = export_render(gif_opts)
    assert gif.exists() and gif.stat().st_size > 500


def test_still_png_and_html(tmp_path: Path, tiny_options: RenderOptions) -> None:
    png_opts = tiny_options.copy(output=str(tmp_path / "still.png"), year=1880)
    from voxgraph.export import export_still

    path = export_still(png_opts, Path(png_opts.output))
    assert path.exists()
    html = write_preview_html(tiny_options, tmp_path / "preview.html")
    body = html.read_text(encoding="utf-8")
    assert "VOXGRAPH PREVIEW" in body
    assert "empires-area" not in body or "British Empire" in body
    assert "year" in body


def test_srt_mentions_leader(tiny_options: RenderOptions) -> None:
    dataset = load_preset("empires-area")
    text = build_srt(dataset, tiny_options)
    assert "leads" in text
