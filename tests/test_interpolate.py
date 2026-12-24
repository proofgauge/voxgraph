from __future__ import annotations

from voxgraph.interpolate import RankAnimator, ranked, snapshot, value_at, year_at_progress
from voxgraph.presets import load_preset


def test_value_at_interpolates_and_respects_span() -> None:
    dataset = load_preset("world-cities")
    tokyo = dataset.series_by_id()["edo-tokyo"]
    assert value_at(tokyo, 1490, hold_last=True) is None
    mid = value_at(tokyo, 1710, hold_last=True)
    assert mid is not None and 1.0 <= mid <= 1.1
    assert value_at(tokyo, 2025, hold_last=True) == 37.00


def test_ranking_and_top_n() -> None:
    dataset = load_preset("empires-area")
    rows = ranked(dataset, 1920, 5)
    assert len(rows) == 5
    assert rows[0][0].id == "british"
    assert rows[0][1] >= rows[1][1]
    live = snapshot(dataset, 1279)
    assert live[0][0].id == "mongol"


def test_year_progress_and_animator() -> None:
    dataset = load_preset("fleet-strength")
    lo, hi = dataset.span()
    assert year_at_progress(dataset, 0) == lo
    assert year_at_progress(dataset, 1) == hi
    animator = RankAnimator()
    y_for_rank = {0: 10.0, 1: 40.0, 2: 70.0}
    first = animator.step(["a", "b", "c"], {"a": 3, "b": 2, "c": 1}, y_for_rank, instant=True)
    assert [slot.series_id for slot in first] == ["a", "b", "c"]
    moved = animator.step(["b", "a", "c"], {"a": 2, "b": 4, "c": 1}, y_for_rank, instant=False)
    by_id = {slot.series_id: slot for slot in moved}
    assert by_id["b"].y < 40.0
    assert by_id["a"].y > 10.0
