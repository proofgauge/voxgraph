"""SubRip captions timed to the rendered frame sequence."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from voxgraph._output import check_paths, gif_tick, staged_output
from voxgraph.data import Dataset, era_at, format_value
from voxgraph.interpolate import frame_count, ranked, year_at_progress
from voxgraph.options import RenderOptions, output_kind


def _ts(seconds: float) -> str:
    millis = int(round(max(0.0, seconds) * 1000))
    hours, rem = divmod(millis, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def _blocks(dataset: Dataset, options: RenderOptions) -> Iterator[str]:
    """Use frame boundaries for every cue, including the final frame's end."""
    total = frame_count(options.duration, options.fps)
    if options.fps > 1000:
        raise ValueError("SRT timestamps require at most 1000 frames per second")
    gif = output_kind(options.output) == "gif"

    def timestamp(index: int) -> str:
        if gif:
            return _ts(gif_tick(index, options.fps) / 100)
        return _ts(index / options.fps)

    last_key = None
    number = 0
    start = timestamp(0)
    text = ""
    for index in range(total):
        progress = 0.0 if total == 1 else index / (total - 1)
        year = year_at_progress(dataset, progress)
        era = era_at(dataset, year)
        rows = ranked(dataset, year, options.top_n)
        leader = rows[0][0].name if rows else None
        era_label = era.label if era else dataset.title
        shown = int(year + 0.5)
        key = (shown, leader, era_label)
        if key == last_key:
            continue

        if last_key is not None:
            end = timestamp(index)
            yield f"{number}\n{start} --> {end}\n{text}\n"
            start = end
        number += 1
        last_key = key
        if rows:
            summary = f"{leader} leads at {format_value(dataset, rows[0][1])}"
        else:
            summary = "No ranked observations for this year."
        # Embedded line breaks must not split a single caption into invalid blocks.
        label = " ".join(era_label.split())
        text = f"{shown}  ·  {label}\n{' '.join(summary.split())}"

    yield f"{number}\n{start} --> {timestamp(total)}\n{text}\n"


def build_srt(dataset: Dataset, options: RenderOptions) -> str:
    return "\n".join(_blocks(dataset, options))


def write_srt(path: str | Path, dataset: Dataset, options: RenderOptions) -> Path:
    out = Path(path)
    check_paths(out, options=options)
    with staged_output(out) as staged, staged.open("w", encoding="utf-8", newline="\n") as stream:
        for index, block in enumerate(_blocks(dataset, options)):
            chunk = "\n" + block if index else block
            if stream.write(chunk) != len(chunk):
                raise OSError(f"Incomplete subtitle write for {out}")
    return out
