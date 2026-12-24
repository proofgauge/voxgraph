"""SubRip caption export timed to the rendered documentary."""

from __future__ import annotations

from pathlib import Path

from voxgraph.data import Dataset, era_at, format_value
from voxgraph.interpolate import frame_count, ranked, year_at_progress
from voxgraph.options import RenderOptions


def _ts(seconds: float) -> str:
    millis = int(round(max(0.0, seconds) * 1000))
    hours, rem = divmod(millis, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def build_srt(dataset: Dataset, options: RenderOptions) -> str:
    total = frame_count(options.duration, options.fps)
    cues: list[tuple[float, float, str]] = []
    last_key = None
    cue_start = 0.0
    cue_text = ""
    for index in range(total):
        progress = 0.0 if total == 1 else index / (total - 1)
        year = year_at_progress(dataset, progress)
        t = index / options.fps
        era = era_at(dataset, year)
        rows = ranked(dataset, year, options.top_n)
        leader = rows[0][0].name if rows else "—"
        value = format_value(dataset, rows[0][1]) if rows else ""
        era_label = era.label if era else dataset.title
        shown = int(year + 0.5)
        text = f"{shown}  ·  {era_label}\n{leader} leads at {value}".strip()
        key = (shown, leader, era_label)
        if last_key is None:
            last_key = key
            cue_text = text
            cue_start = t
            continue
        if key != last_key:
            cues.append((cue_start, t, cue_text))
            cue_start = t
            cue_text = text
            last_key = key
    end = options.duration
    if cue_text:
        cues.append((cue_start, end, cue_text))

    # Keep captions readable: merge nothing else, but drop zero-length tails.
    lines: list[str] = []
    number = 1
    for start, stop, text in cues:
        if stop - start < 0.04:
            continue
        lines.append(str(number))
        lines.append(f"{_ts(start)} --> {_ts(stop)}")
        lines.append(text)
        lines.append("")
        number += 1
    return "\n".join(lines).rstrip() + "\n"


def write_srt(path: str | Path, dataset: Dataset, options: RenderOptions) -> Path:
    out = Path(path)
    out.write_text(build_srt(dataset, options), encoding="utf-8")
    return out
