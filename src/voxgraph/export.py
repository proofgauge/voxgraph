"""PNG frames, H.264 MP4, GIF, and optional audio mux via FFmpeg."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from voxgraph._output import staged_output
from voxgraph.data import Dataset
from voxgraph.options import RenderOptions, load_options_dataset, output_kind
from voxgraph.render import render_sequence, render_still
from voxgraph.srt import write_srt


class ExportError(RuntimeError):
    """Raised when FFmpeg or filesystem export fails."""


def ffmpeg_bin() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise ExportError("FFmpeg is required for MP4 and GIF export but was not found on PATH.")
    return path


def _run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        tail = "\n".join(detail[-12:])
        raise ExportError(f"FFmpeg failed ({proc.returncode}):\n{tail}")


def write_frames(
    options: RenderOptions,
    frames_dir: str | Path,
    dataset: Dataset | None = None,
) -> list[Path]:
    out_dir = Path(frames_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for index, _year, image in render_sequence(options, dataset=dataset):
        path = out_dir / f"frame_{index:05d}.png"
        image.save(path, format="PNG")
        written.append(path)
    return written


def encode_mp4(
    frames_dir: Path,
    output: Path,
    fps: int,
    audio: str | None = None,
) -> Path:
    final = Path(output)
    with staged_output(final) as output:
        ffmpeg = ffmpeg_bin()
        pattern = str(frames_dir / "frame_%05d.png")
        silent = output if not audio else output.with_suffix(".silent.mp4")
        cmd = [
            ffmpeg,
            "-y",
            "-framerate",
            str(fps),
            "-i",
            pattern,
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "18",
            "-preset",
            "medium",
            "-movflags",
            "+faststart",
            str(silent),
        ]
        _run(cmd)
        if audio:
            audio_path = Path(audio)
            if not audio_path.exists():
                raise ExportError(f"Audio file not found: {audio_path}")
            mux = [
                ffmpeg,
                "-y",
                "-i",
                str(silent),
                "-i",
                str(audio_path),
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-shortest",
                str(output),
            ]
            _run(mux)
            if silent != output and silent.exists():
                silent.unlink()
        return final


def encode_gif(frames_dir: Path, output: Path, fps: int) -> Path:
    final = Path(output)
    with staged_output(final) as output:
        ffmpeg = ffmpeg_bin()
        pattern = str(frames_dir / "frame_%05d.png")
        with tempfile.TemporaryDirectory(prefix="voxgraph-gif-") as tmp:
            palette = Path(tmp) / "palette.png"
            _run(
                [
                    ffmpeg,
                    "-y",
                    "-framerate",
                    str(fps),
                    "-i",
                    pattern,
                    "-vf",
                    "palettegen=stats_mode=diff:max_colors=192",
                    str(palette),
                ]
            )
            _run(
                [
                    ffmpeg,
                    "-y",
                    "-framerate",
                    str(fps),
                    "-i",
                    pattern,
                    "-i",
                    str(palette),
                    "-lavfi",
                    "paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle",
                    str(output),
                ]
            )
        return final


def export_still(options: RenderOptions, output: Path, dataset: Dataset | None = None) -> Path:
    image = render_still(options, dataset=dataset)
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output)
    return output


def export_render(options: RenderOptions) -> Path:
    dataset = load_options_dataset(options)
    output = Path(options.output)
    kind = output_kind(output)
    if options.frames_dir:
        write_frames(options, options.frames_dir, dataset=dataset)
    if kind == "still":
        path = export_still(options, output, dataset=dataset)
    elif kind == "html":
        from voxgraph.html_preview import write_preview_html

        path = write_preview_html(options, output, dataset=dataset)
    else:
        with tempfile.TemporaryDirectory(prefix="voxgraph-frames-") as tmp:
            frames = Path(tmp)
            write_frames(options, frames, dataset=dataset)
            if kind == "gif":
                path = encode_gif(frames, output, options.fps)
            else:
                path = encode_mp4(frames, output, options.fps, audio=options.audio)
    if options.export_srt:
        write_srt(output.with_suffix(".srt"), dataset, options)
    return path


def save_png(image: Image.Image, path: str | Path) -> Path:
    final = Path(path)
    with staged_output(final) as out:
        image.save(out, format="PNG", optimize=True)
        return final
