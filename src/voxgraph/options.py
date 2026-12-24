"""Resolved render options shared by CLI, studio, and exporters."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any

from voxgraph.data import Dataset, DatasetError, load_dataset
from voxgraph.modes import MODES
from voxgraph.presets import PRESET_IDS, load_preset
from voxgraph.themes import get_theme

ASPECTS = {
    "16:9": (1920, 1080),
    "9:16": (1080, 1920),
}


@dataclass
class RenderOptions:
    preset: str | None = "empires-area"
    data: str | None = None
    mode: str = "bar-race"
    theme: str = "vox-editorial"
    aspect: str = "16:9"
    top_n: int = 8
    fps: int = 30
    duration: float = 12.0
    font_scale: float = 1.0
    grain: float | None = None
    audio: str | None = None
    export_srt: bool = False
    output: str = "voxgraph.mp4"
    frames_dir: str | None = None
    width: int | None = None
    height: int | None = None
    year: float | None = None
    config: str | None = None
    title: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def copy(self, **changes: Any) -> RenderOptions:
        return replace(self, **changes)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload.pop("extra", None)
        return payload


def aspect_size(
    aspect: str,
    width: int | None = None,
    height: int | None = None,
) -> tuple[int, int]:
    if aspect not in ASPECTS:
        raise ValueError(f"Unknown aspect '{aspect}'. Use 16:9 or 9:16.")
    base_w, base_h = ASPECTS[aspect]
    if width and height:
        return int(width), int(height)
    if width:
        return int(width), int(round(width * base_h / base_w))
    if height:
        return int(round(height * base_w / base_h)), int(height)
    return base_w, base_h


def validate_options(options: RenderOptions) -> RenderOptions:
    if options.mode not in MODES:
        raise ValueError(f"Unknown mode '{options.mode}'. Choose one of: {', '.join(MODES)}")
    get_theme(options.theme)
    if options.aspect not in ASPECTS:
        raise ValueError("Aspect must be 16:9 or 9:16.")
    if options.top_n < 1:
        raise ValueError("--top-n must be at least 1.")
    if options.fps < 1:
        raise ValueError("--fps must be at least 1.")
    if options.duration <= 0:
        raise ValueError("--duration must be positive.")
    if options.font_scale <= 0:
        raise ValueError("--font-scale must be positive.")
    if options.grain is not None and not 0 <= options.grain <= 1:
        raise ValueError("--grain must be between 0 and 1.")
    if not options.data and not options.preset:
        raise ValueError("Provide --preset or --data.")
    if options.preset and options.preset not in PRESET_IDS and not options.data:
        raise ValueError(f"Unknown preset '{options.preset}'.")
    return options


def load_options_dataset(options: RenderOptions) -> Dataset:
    if options.data:
        dataset = load_dataset(options.data)
    elif options.preset:
        dataset = load_preset(options.preset)
    else:
        raise DatasetError("No dataset specified.")
    if options.title:
        dataset.title = options.title
    return dataset


def resolve_grain(options: RenderOptions) -> float:
    if options.grain is not None:
        return float(options.grain)
    return get_theme(options.theme).grain_default


def cli_command(options: RenderOptions, *, binary: str = "voxgraph") -> str:
    parts = [binary]
    if options.data:
        parts += ["--data", _quote(options.data)]
    elif options.preset:
        parts += ["--preset", options.preset]
    parts += [
        "--mode",
        options.mode,
        "--theme",
        options.theme,
        "--aspect",
        options.aspect,
        "--top-n",
        str(options.top_n),
        "--fps",
        str(options.fps),
        "--duration",
        _num(options.duration),
        "--font-scale",
        _num(options.font_scale),
        "--grain",
        _num(resolve_grain(options)),
    ]
    if options.audio:
        parts += ["--audio", _quote(options.audio)]
    if options.export_srt:
        parts.append("--export-srt")
    if options.output:
        parts += ["--output", _quote(options.output)]
    return " ".join(parts)


def _num(value: float) -> str:
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return text or "0"


def _quote(value: str) -> str:
    if any(ch.isspace() for ch in value):
        return f'"{value}"'
    return value


def output_kind(path: str | Path) -> str:
    suffix = Path(path).suffix.lower()
    if suffix == ".gif":
        return "gif"
    if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
        return "still"
    if suffix in {".html", ".htm"}:
        return "html"
    return "mp4"
