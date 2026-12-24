"""Built-in historical dataset presets."""

from __future__ import annotations

from importlib.resources import files

import yaml

from voxgraph.data import Dataset, DatasetError, dataset_from_mapping

PRESET_IDS = ("empires-area", "world-cities", "fleet-strength")


def _preset_path(preset_id: str):
    return files("voxgraph").joinpath("preset_data", f"{preset_id}.yaml")


def load_preset(preset_id: str) -> Dataset:
    key = (preset_id or "").strip().lower()
    if key not in PRESET_IDS:
        known = ", ".join(PRESET_IDS)
        raise DatasetError(f"Unknown preset '{preset_id}'. Choose one of: {known}")
    resource = _preset_path(key)
    try:
        text = resource.read_text(encoding="utf-8")
    except (FileNotFoundError, OSError) as exc:
        raise DatasetError(f"Preset '{key}' is missing from the package.") from exc
    payload = yaml.safe_load(text)
    dataset = dataset_from_mapping(payload)
    return dataset


def list_presets() -> list[dict[str, str]]:
    rows = []
    for preset_id in PRESET_IDS:
        dataset = load_preset(preset_id)
        lo, hi = dataset.span()
        rows.append(
            {
                "id": preset_id,
                "title": dataset.title,
                "subtitle": dataset.subtitle,
                "years": f"{int(lo)}–{int(hi)}",
                "series": str(len(dataset.series)),
            }
        )
    return rows
