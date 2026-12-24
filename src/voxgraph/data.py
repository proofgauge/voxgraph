"""Dataset loading for CSV, YAML, and JSON historical series."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


class DatasetError(ValueError):
    """Raised when an input file cannot be parsed into a dataset."""


@dataclass
class Series:
    id: str
    name: str
    values: dict[float, float]
    color: str | None = None
    group: str | None = None
    icon: str | None = None

    def years(self) -> list[float]:
        return sorted(self.values)


@dataclass
class Era:
    start: float
    label: str
    end: float | None = None


@dataclass
class Milestone:
    year: float
    label: str
    series_id: str | None = None


@dataclass
class Dataset:
    title: str
    series: list[Series]
    subtitle: str = ""
    unit: str = ""
    source: str = ""
    notes: str = ""
    value_format: str = "{:.1f}"
    pictogram_unit: float | None = None
    pictogram_glyph: str = "unit"
    eras: list[Era] = field(default_factory=list)
    milestones: list[Milestone] = field(default_factory=list)
    year_min: float | None = None
    year_max: float | None = None
    hold_last: bool = True

    def span(self) -> tuple[float, float]:
        years: list[float] = []
        for item in self.series:
            years.extend(item.values)
        if not years:
            raise DatasetError("Dataset has no yearly observations.")
        lo = self.year_min if self.year_min is not None else min(years)
        hi = self.year_max if self.year_max is not None else max(years)
        if hi < lo:
            raise DatasetError("year_max is earlier than year_min.")
        return float(lo), float(hi)

    def series_by_id(self) -> dict[str, Series]:
        return {item.id: item for item in self.series}


def slugify(name: str) -> str:
    cleaned = []
    for ch in name.strip().lower():
        if ch.isalnum():
            cleaned.append(ch)
        elif ch in {" ", "-", "_", "/", "."}:
            cleaned.append("-")
    slug = "".join(cleaned).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug or "series"


def _as_float(value: Any, field_name: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise DatasetError(f"Invalid {field_name}: {value!r}") from exc


def _parse_values(raw: Any) -> dict[float, float]:
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return {_as_float(k, "year"): _as_float(v, "value") for k, v in raw.items()}
    if isinstance(raw, list):
        out: dict[float, float] = {}
        for row in raw:
            if isinstance(row, dict):
                year = row.get("year", row.get("t"))
                value = row.get("value", row.get("v"))
                out[_as_float(year, "year")] = _as_float(value, "value")
            elif isinstance(row, (list, tuple)) and len(row) >= 2:
                out[_as_float(row[0], "year")] = _as_float(row[1], "value")
            else:
                raise DatasetError(f"Unsupported values row: {row!r}")
        return out
    raise DatasetError("Series values must be a mapping or a list of observations.")


def _parse_eras(raw: Any) -> list[Era]:
    if not raw:
        return []
    eras: list[Era] = []
    for item in raw:
        if isinstance(item, str):
            raise DatasetError("Era entries must be objects with start/year and label.")
        start = item.get("start", item.get("year"))
        eras.append(
            Era(
                start=_as_float(start, "era start"),
                label=str(item.get("label", item.get("name", ""))).strip(),
                end=_as_float(item["end"], "era end") if item.get("end") is not None else None,
            )
        )
    eras.sort(key=lambda e: e.start)
    for idx, era in enumerate(eras):
        if era.end is None and idx + 1 < len(eras):
            era.end = eras[idx + 1].start
    return eras


def _parse_milestones(raw: Any) -> list[Milestone]:
    if not raw:
        return []
    out: list[Milestone] = []
    for item in raw:
        out.append(
            Milestone(
                year=_as_float(item.get("year"), "milestone year"),
                label=str(item.get("label", item.get("text", ""))).strip(),
                series_id=item.get("series_id") or item.get("id") or item.get("series"),
            )
        )
    out.sort(key=lambda m: m.year)
    return out


def dataset_from_mapping(payload: dict[str, Any]) -> Dataset:
    if not isinstance(payload, dict):
        raise DatasetError("Dataset document must be a mapping.")
    raw_series = payload.get("series") or payload.get("entities") or payload.get("data")
    series: list[Series] = []
    if isinstance(raw_series, dict):
        for name, values in raw_series.items():
            series.append(
                Series(
                    id=slugify(str(name)),
                    name=str(name),
                    values=_parse_values(values),
                )
            )
    elif isinstance(raw_series, list):
        for item in raw_series:
            if not isinstance(item, dict):
                raise DatasetError("Each series entry must be an object.")
            name = str(item.get("name") or item.get("label") or item.get("id") or "").strip()
            if not name:
                raise DatasetError("Series is missing a name.")
            sid = str(item.get("id") or slugify(name))
            values = item.get("values", item.get("observations", item.get("points")))
            series.append(
                Series(
                    id=sid,
                    name=name,
                    values=_parse_values(values),
                    color=item.get("color"),
                    group=item.get("group"),
                    icon=item.get("icon"),
                )
            )
    else:
        raise DatasetError("Dataset must include a 'series' list or mapping.")
    if not series:
        raise DatasetError("Dataset contains no series.")
    pictogram_unit = payload.get("pictogram_unit")
    return Dataset(
        title=str(payload.get("title") or "Untitled series"),
        subtitle=str(payload.get("subtitle") or ""),
        unit=str(payload.get("unit") or ""),
        source=str(payload.get("source") or ""),
        notes=str(payload.get("notes") or ""),
        value_format=str(payload.get("value_format") or "{:.1f}"),
        pictogram_unit=float(pictogram_unit) if pictogram_unit is not None else None,
        pictogram_glyph=str(payload.get("pictogram_glyph") or "unit"),
        series=series,
        eras=_parse_eras(payload.get("eras")),
        milestones=_parse_milestones(payload.get("milestones")),
        year_min=(
            _as_float(payload["year_min"], "year_min")
            if payload.get("year_min") is not None
            else None
        ),
        year_max=(
            _as_float(payload["year_max"], "year_max")
            if payload.get("year_max") is not None
            else None
        ),
        hold_last=bool(payload.get("hold_last", True)),
    )


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise DatasetError(f"Cannot read {path}: {exc}") from exc


def load_json(path: Path) -> Dataset:
    try:
        payload = json.loads(_read_text(path))
    except json.JSONDecodeError as exc:
        raise DatasetError(f"Invalid JSON in {path}: {exc}") from exc
    return dataset_from_mapping(payload)


def load_yaml(path: Path) -> Dataset:
    try:
        payload = yaml.safe_load(_read_text(path))
    except yaml.YAMLError as exc:
        raise DatasetError(f"Invalid YAML in {path}: {exc}") from exc
    return dataset_from_mapping(payload)


def _csv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    text = _read_text(path)
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(text.splitlines(), dialect=dialect)
    if not reader.fieldnames:
        raise DatasetError(f"CSV {path} has no header row.")
    fields = [name.strip() for name in reader.fieldnames]
    rows = []
    for raw in reader:
        row = {(k or "").strip(): (v or "").strip() for k, v in raw.items()}
        if any(row.values()):
            rows.append(row)
    return fields, rows


def _norm(name: str) -> str:
    return name.strip().lower().replace(" ", "_")


def load_csv(path: Path) -> Dataset:
    fields, rows = _csv_rows(path)
    if not rows:
        raise DatasetError(f"CSV {path} has no data rows.")
    lookup = {_norm(name): name for name in fields}
    year_key = lookup.get("year") or lookup.get("date") or lookup.get("t")
    entity_key = (
        lookup.get("entity")
        or lookup.get("name")
        or lookup.get("series")
        or lookup.get("id")
        or lookup.get("country")
        or lookup.get("city")
    )
    value_key = lookup.get("value") or lookup.get("amount") or lookup.get("y")
    long_form = bool(year_key and entity_key and value_key)

    grouped: dict[str, Series] = {}
    title = path.stem.replace("-", " ").replace("_", " ").title()
    unit = ""
    subtitle = ""

    if long_form:
        color_key = lookup.get("color")
        group_key = lookup.get("group")
        id_key = lookup.get("id")
        unit_key = lookup.get("unit")
        for row in rows:
            name = row[entity_key]
            sid = row[id_key] if id_key and row.get(id_key) else slugify(name)
            item = grouped.get(sid)
            if item is None:
                item = Series(
                    id=sid,
                    name=name,
                    values={},
                    color=row.get(color_key) or None if color_key else None,
                    group=row.get(group_key) or None if group_key else None,
                )
                grouped[sid] = item
            item.values[_as_float(row[year_key], "year")] = _as_float(row[value_key], "value")
            if unit_key and row.get(unit_key):
                unit = row[unit_key]
    else:
        if not year_key:
            year_key = fields[0]
        value_fields = [name for name in fields if name != year_key]
        if not value_fields:
            raise DatasetError("Wide CSV needs a year column and at least one series column.")
        for name in value_fields:
            grouped[slugify(name)] = Series(id=slugify(name), name=name, values={})
        for row in rows:
            year = _as_float(row[year_key], "year")
            for name in value_fields:
                cell = row.get(name, "")
                if cell == "":
                    continue
                grouped[slugify(name)].values[year] = _as_float(cell, "value")

    series = [item for item in grouped.values() if item.values]
    if not series:
        raise DatasetError(f"CSV {path} produced no usable series.")
    return Dataset(title=title, subtitle=subtitle, unit=unit, series=series, source=str(path.name))


def load_dataset(path: str | Path) -> Dataset:
    file_path = Path(path)
    if not file_path.exists():
        raise DatasetError(f"Data file not found: {file_path}")
    suffix = file_path.suffix.lower()
    if suffix == ".json":
        return load_json(file_path)
    if suffix in {".yaml", ".yml"}:
        return load_yaml(file_path)
    if suffix in {".csv", ".tsv", ".txt"}:
        return load_csv(file_path)
    raise DatasetError(f"Unsupported data format '{suffix}'. Use CSV, YAML, or JSON.")


def format_value(dataset: Dataset, value: float) -> str:
    try:
        body = dataset.value_format.format(value)
    except (ValueError, KeyError):
        body = f"{value:.1f}"
    if dataset.unit:
        return f"{body} {dataset.unit}"
    return body


def era_at(dataset: Dataset, year: float) -> Era | None:
    current: Era | None = None
    for era in dataset.eras:
        in_window = year + 1e-9 >= era.start and (
            era.end is None or year < era.end - 1e-9 or era.end == era.start
        )
        last_edge = (
            era.end is not None
            and abs(year - era.end) < 1e-6
            and era is dataset.eras[-1]
        )
        if in_window or last_edge:
            current = era
    if current is None and dataset.eras and year >= dataset.eras[-1].start:
        current = dataset.eras[-1]
    return current
