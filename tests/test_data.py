from __future__ import annotations

from pathlib import Path

import pytest
from tests.conftest import EXAMPLES

from voxgraph.data import DatasetError, era_at, load_csv, load_dataset, slugify
from voxgraph.presets import PRESET_IDS, list_presets, load_preset


def test_slugify() -> None:
    assert slugify("British Empire") == "british-empire"
    assert slugify("São Paulo") == "são-paulo" or slugify("Sao Paulo") == "sao-paulo"


def test_load_long_csv() -> None:
    dataset = load_dataset(EXAMPLES / "sample-long.csv")
    assert dataset.unit == "million"
    names = {item.name for item in dataset.series}
    assert names == {"Lisbon", "Antwerp"}
    lisbon = next(item for item in dataset.series if item.name == "Lisbon")
    assert lisbon.values[1500] == 0.06


def test_load_wide_csv() -> None:
    dataset = load_csv(EXAMPLES / "sample-wide.csv")
    assert len(dataset.series) == 3
    assert dataset.span() == (1900.0, 1950.0)


def test_load_json_and_yaml(tmp_path: Path) -> None:
    json_ds = load_dataset(EXAMPLES / "sample.json")
    assert json_ds.title == "Harbor Throughput"
    assert era_at(json_ds, 1910).label == "Steam peak"
    yaml_path = tmp_path / "mini.yaml"
    yaml_path.write_text(
        "title: Mini\nseries:\n  - name: One\n    values:\n      1: 2\n      2: 3\n",
        encoding="utf-8",
    )
    yaml_ds = load_dataset(yaml_path)
    assert yaml_ds.series[0].values[2] == 3


def test_missing_and_bad_files(tmp_path: Path) -> None:
    with pytest.raises(DatasetError):
        load_dataset(tmp_path / "nope.csv")
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    with pytest.raises(DatasetError):
        load_dataset(bad)
    weird = tmp_path / "notes.md"
    weird.write_text("hello", encoding="utf-8")
    with pytest.raises(DatasetError):
        load_dataset(weird)


def test_presets_load() -> None:
    rows = list_presets()
    assert {row["id"] for row in rows} == set(PRESET_IDS)
    empires = load_preset("empires-area")
    cities = load_preset("world-cities")
    fleet = load_preset("fleet-strength")
    assert empires.span()[0] == 1
    assert cities.span() == (1500.0, 2025.0)
    assert fleet.unit == "ships"
    assert any(item.id == "british" for item in empires.series)
    assert any(item.name == "Tokyo" for item in cities.series)
    assert any(item.id == "us-navy" for item in fleet.series)
    with pytest.raises(DatasetError):
        load_preset("not-a-preset")
