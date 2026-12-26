"""PNG frames, H.264 MP4, GIF, and optional audio mux via FFmpeg."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from contextlib import ExitStack
from pathlib import Path

from PIL import Image

from voxgraph._output import staged_output
from voxgraph._sequence import ExportError, frame_paths, staged_frames, verify_receipt
from voxgraph.data import Dataset
from voxgraph.interpolate import frame_count
from voxgraph.options import RenderOptions, load_options_dataset, output_kind
from voxgraph.render import render_sequence, render_still
from voxgraph.srt import write_srt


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
    count = frame_count(options.duration, options.fps)
    with staged_frames(out_dir, count) as files:
        rendered = render_sequence(options, dataset=dataset)
        dimensions = None
        for number, (index, _year, image) in enumerate(rendered):
            if index != number or number >= count:
                raise ExportError(f"Unexpected frame index {index}")
            if dimensions is None:
                dimensions = image.size
            if image.size != dimensions:
                raise ExportError(f"Frame {index} changed size")
            image.save(files[number], format="PNG")
    return frame_paths(out_dir, count)


def _sequence(directory: Path, fps: int) -> tuple[str, int]:
    """Reject gaps and mixed frame sizes before FFmpeg silently truncates the clip."""
    if fps <= 0:
        raise ExportError("Frame rate must be positive")
    dimensions = None
    paths = list(directory.glob("frame_*.png"))
    if not paths:
        raise ExportError(f"No frames in {directory}")
    verify_receipt(directory, frame_paths(directory, len(paths)))
    for index in range(len(paths)):
        path = directory / f"frame_{index:05d}.png"
        if not path.is_file():
            raise ExportError(f"Missing frame {path}")
        try:
            with Image.open(path) as frame:
                if frame.format != "PNG":
                    raise ExportError(f"Expected a PNG frame at {path}")
                if dimensions is None:
                    dimensions = frame.size
                if frame.size != dimensions:
                    raise ExportError(f"Expected {dimensions} pixels at {path}, found {frame.size}")
                frame.verify()
        except (OSError, SyntaxError) as exc:
            raise ExportError(f"Invalid frame {path}") from exc
    return str(Path(str(directory).replace("%", "%%")) / "frame_%05d.png"), len(paths)


def encode_mp4(
    frames_dir: Path,
    output: Path,
    fps: int,
    audio: str | None = None,
) -> Path:
    final = Path(output)
    with staged_output(final) as output:
        ffmpeg = ffmpeg_bin()
        pattern, frame_count = _sequence(frames_dir, fps)
        silent = output if not audio else output.with_suffix(".silent.mp4")
        cmd = [
            ffmpeg,
            "-y",
            "-xerror",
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
            if not audio_path.is_file():
                raise ExportError(f"Audio file not found: {audio_path}")
            mux = [
                ffmpeg,
                "-y",
                "-i",
                str(silent),
                "-i",
                str(audio_path),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-af",
                "apad",
                "-movflags",
                "+faststart",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-t",
                f"{frame_count / fps:.9f}",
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
        pattern, _ = _sequence(frames_dir, fps)
        with tempfile.TemporaryDirectory(prefix="voxgraph-gif-") as tmp:
            palette = Path(tmp) / "palette.png"
            _run(
                [
                    ffmpeg,
                    "-y",
                    "-xerror",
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
                    "-xerror",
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
    with staged_output(output) as staged:
        image.save(staged)
    return output


def export_render(options: RenderOptions) -> Path:
    dataset = load_options_dataset(options)
    output = Path(options.output)
    kind = output_kind(output)
    if options.frames_dir and kind in ("still", "html"):
        directory = Path(options.frames_dir)
        if output.parent.resolve() == directory.resolve() and output.match("frame_*.png"):
            raise ExportError("Choose a still output outside the numbered frame sequence.")
        write_frames(options, directory, dataset=dataset)
    if kind == "still":
        path = export_still(options, output, dataset=dataset)
    elif kind == "html":
        from voxgraph.html_preview import write_preview_html

        path = write_preview_html(options, output, dataset=dataset)
    else:
        with ExitStack() as stack:
            frames = options.frames_dir or stack.enter_context(
                tempfile.TemporaryDirectory(prefix="voxgraph-frames-")
            )
            write_frames(options, frames, dataset=dataset)
            if kind == "gif":
                path = encode_gif(Path(frames), output, options.fps)
            else:
                path = encode_mp4(Path(frames), output, options.fps, audio=options.audio)
    if options.export_srt:
        write_srt(output.with_suffix(".srt"), dataset, options)
    return path


def save_png(image: Image.Image, path: str | Path) -> Path:
    final = Path(path)
    with staged_output(final) as out:
        image.save(out, format="PNG", optimize=True)
        return final
