"""YAML/JSON config file loading."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from voxgraph.options import RenderOptions


def load_config(path: str | Path) -> dict[str, Any]:
    file_path = Path(path)
    text = file_path.read_text(encoding="utf-8")
    suffix = file_path.suffix.lower()
    payload = json.loads(text) if suffix == ".json" else yaml.safe_load(text)
    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise ValueError(f"Config {file_path} must be a mapping.")
    return payload


_ALIASES = {
    "top-n": "top_n",
    "font-scale": "font_scale",
    "export-srt": "export_srt",
    "frames-dir": "frames_dir",
}


def merge_config(options: RenderOptions, payload: dict[str, Any]) -> RenderOptions:
    data = options.to_dict()
    for key, value in payload.items():
        field = _ALIASES.get(str(key), str(key).replace("-", "_"))
        if field in data and value is not None:
            data[field] = value
    return RenderOptions(**{k: data[k] for k in RenderOptions.__dataclass_fields__ if k != "extra"})
