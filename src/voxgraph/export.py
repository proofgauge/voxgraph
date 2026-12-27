"""PNG frames, H.264 MP4, GIF, and optional audio mux via FFmpeg."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from contextlib import ExitStack
from pathlib import Path

from PIL import Image

from voxgraph._output import check_paths, gif_tick, staged_output
from voxgraph._sequence import (
    ExportError,
    frame_paths,
    staged_frames,
    staged_render,
    verify_receipt,
)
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


def _render_frames(options: RenderOptions, files: list[Path], dataset: Dataset | None) -> None:
    dimensions = None
    count = 0
    for index, _year, image in render_sequence(options, dataset=dataset):
        if index != count or count >= len(files):
            raise ExportError(f"Unexpected frame index {index}")
        if dimensions is None:
            dimensions = image.size
        if image.size != dimensions:
            raise ExportError(f"Frame {index} changed size")
        image.save(files[index], format="PNG")
        count += 1
    if count != len(files):
        raise ExportError(f"Expected {len(files)} frames, rendered {count}")


def write_frames(
    options: RenderOptions,
    frames_dir: str | Path,
    dataset: Dataset | None = None,
) -> list[Path]:
    out_dir = Path(frames_dir)
    check_paths(options=options, frames_dir=out_dir)
    count = frame_count(options.duration, options.fps)
    with staged_frames(out_dir, count) as files:
        _render_frames(options, files, dataset)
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
    check_paths(final, audio=audio, frames_dir=frames_dir)
    if audio and not Path(audio).is_file():
        raise ExportError(f"Audio file not found: {audio}")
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
            mux = [
                ffmpeg,
                "-y",
                "-xerror",
                "-i",
                str(silent),
                "-i",
                str(audio),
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
    check_paths(final, frames_dir=frames_dir)
    if not 1 <= fps <= 100:
        raise ExportError("GIF frame rate must be between 1 and 100 fps")
    with staged_output(final) as output:
        ffmpeg = ffmpeg_bin()
        pattern, count = _sequence(frames_dir, fps)
        # GIF timestamps are rounded to centiseconds. Specify the remaining
        # interval so FFmpeg does not repeat the previous delay at the end.
        last_tick = gif_tick(count - 1, fps)
        end_tick = gif_tick(count, fps)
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
                    "-final_delay",
                    str(end_tick - last_tick),
                    str(output),
                ]
            )
        return final


def export_still(options: RenderOptions, output: Path, dataset: Dataset | None = None) -> Path:
    check_paths(output, options=options)
    image = render_still(options, dataset=dataset)
    with staged_output(output) as staged:
        image.save(staged)
    return output


def export_render(options: RenderOptions) -> Path:
    """Render once and publish the main file, captions and retained frames together."""
    output = Path(options.output)
    kind = output_kind(output)
    targets = [output]
    if options.export_srt:
        targets.append(output.with_suffix(".srt"))
    directory = Path(options.frames_dir) if options.frames_dir else None
    check_paths(*targets, options=options, frames_dir=directory)
    if kind == "mp4" and options.audio and not Path(options.audio).is_file():
        raise ExportError(f"Audio file not found: {options.audio}")
    if kind == "gif" and options.fps > 100:
        raise ExportError("GIF frame rate must be between 1 and 100 fps")
    count = frame_count(options.duration, options.fps)
    if kind in ("gif", "mp4"):
        ffmpeg_bin()
    dataset = load_options_dataset(options)
    with staged_render(targets, directory, count) as (outputs, frames), ExitStack() as stack:
        if options.export_srt:
            write_srt(outputs[1], dataset, options)

        if frames:
            _render_frames(options, frames, dataset)
        if kind == "still":
            export_still(options, outputs[0], dataset=dataset)
        elif kind == "html":
            from voxgraph.html_preview import write_preview_html

            write_preview_html(options, outputs[0], dataset=dataset)
        else:
            if frames:
                source = frames[0].parent
            else:
                tmp = stack.enter_context(tempfile.TemporaryDirectory(prefix="voxgraph-frames-"))
                source = Path(tmp)
                write_frames(options, source, dataset=dataset)
            if kind == "gif":
                encode_gif(source, outputs[0], options.fps)
            else:
                encode_mp4(source, outputs[0], options.fps, audio=options.audio)
    return output


def save_png(image: Image.Image, path: str | Path) -> Path:
    final = Path(path)
    with staged_output(final) as out:
        image.save(out, format="PNG", optimize=True)
        return final
