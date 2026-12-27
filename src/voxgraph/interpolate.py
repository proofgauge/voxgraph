"""Time interpolation, ranking, and overtake easing."""

from __future__ import annotations

import math
from dataclasses import dataclass

from voxgraph.data import Dataset, Series


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def ease_in_out_cubic(t: float) -> float:
    t = min(1.0, max(0.0, t))
    if t < 0.5:
        return 4.0 * t * t * t
    return 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def ease_out_cubic(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 1.0 - (1.0 - t) ** 3


def series_active_span(series: Series) -> tuple[float, float] | None:
    years = series.years()
    if not years:
        return None
    return years[0], years[-1]


def value_at(series: Series, year: float, *, hold_last: bool = True) -> float | None:
    years = series.years()
    if not years:
        return None
    if year < years[0] - 1e-9:
        return None
    if year > years[-1] + 1e-9:
        if not hold_last:
            return None
        last = series.values[years[-1]]
        return last if last > 0 else None
    if year in series.values:
        value = series.values[year]
        return value if value > 0 else None
    lo = years[0]
    hi = years[-1]
    for idx in range(len(years) - 1):
        if years[idx] <= year <= years[idx + 1]:
            lo = years[idx]
            hi = years[idx + 1]
            break
    v0 = series.values[lo]
    v1 = series.values[hi]
    if hi == lo:
        return v0 if v0 > 0 else None
    t = (year - lo) / (hi - lo)
    # Cosine ease between documentary keyframes keeps motion readable.
    te = 0.5 - 0.5 * math.cos(t * math.pi)
    value = _lerp(v0, v1, te)
    if value <= 0 and v0 <= 0 and v1 <= 0:
        return None
    return max(0.0, value)


def snapshot(dataset: Dataset, year: float) -> list[tuple[Series, float]]:
    rows: list[tuple[Series, float]] = []
    for series in dataset.series:
        value = value_at(series, year, hold_last=dataset.hold_last)
        if value is None or value <= 0:
            continue
        rows.append((series, value))
    rows.sort(key=lambda item: (-item[1], item[0].name.lower()))
    return rows


def ranked(dataset: Dataset, year: float, top_n: int) -> list[tuple[Series, float]]:
    return snapshot(dataset, year)[: max(1, top_n)]


@dataclass
class RankSlot:
    series_id: str
    y: float
    rank: int
    value: float


class RankAnimator:
    """Smooth vertical ranking with slower easing while bars overtake."""

    def __init__(self, settle: float = 0.22, overtake: float = 0.12) -> None:
        self.settle = settle
        self.overtake = overtake
        self.positions: dict[str, float] = {}
        self.prev_rank: dict[str, int] = {}

    def reset(self) -> None:
        self.positions.clear()
        self.prev_rank.clear()

    def step(
        self,
        ranked_ids: list[str],
        values: dict[str, float],
        y_for_rank: dict[int, float],
        *,
        instant: bool = False,
    ) -> list[RankSlot]:
        live = set(ranked_ids)
        for sid in list(self.positions):
            if sid not in live:
                self.positions.pop(sid, None)
                self.prev_rank.pop(sid, None)

        slots: list[RankSlot] = []
        overtakers = set()
        for rank, sid in enumerate(ranked_ids):
            previous = self.prev_rank.get(sid)
            if previous is not None and previous != rank:
                overtakers.add(sid)
                if previous < len(ranked_ids):
                    overtakers.add(ranked_ids[previous] if previous < len(ranked_ids) else sid)

        for rank, sid in enumerate(ranked_ids):
            target = y_for_rank[rank]
            if instant or sid not in self.positions:
                self.positions[sid] = target
            else:
                rate = self.overtake if sid in overtakers else self.settle
                self.positions[sid] = _lerp(self.positions[sid], target, rate)
            self.prev_rank[sid] = rank
            slots.append(
                RankSlot(
                    series_id=sid,
                    y=self.positions[sid],
                    rank=rank,
                    value=values[sid],
                )
            )
        slots.sort(key=lambda slot: slot.y)
        return slots


def year_at_progress(dataset: Dataset, progress: float) -> float:
    lo, hi = dataset.span()
    t = min(1.0, max(0.0, progress))
    return _lerp(lo, hi, t)


def frame_count(duration: float, fps: int) -> int:
    if isinstance(fps, bool) or not isinstance(fps, int) or fps < 1:
        raise ValueError("Frame rate must be a positive integer")
    frames = float(duration) * fps
    if not math.isfinite(frames) or frames <= 0:
        raise ValueError("Duration must be finite and positive")
    return max(1, round(frames))
