"""Documentary visual themes."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    id: str
    name: str
    background: tuple[int, int, int]
    background_alt: tuple[int, int, int]
    ink: tuple[int, int, int]
    muted: tuple[int, int, int]
    accent: tuple[int, int, int]
    accent_alt: tuple[int, int, int]
    bar_track: tuple[int, int, int]
    rule: tuple[int, int, int]
    badge_bg: tuple[int, int, int]
    badge_ink: tuple[int, int, int]
    panel: tuple[int, int, int]
    grid: tuple[int, int, int]
    palette: tuple[tuple[int, int, int], ...]
    serif_display: bool
    paper: bool
    halftone: bool
    vignette: float
    grain_default: float
    kicker: str


VOX_EDITORIAL = Theme(
    id="vox-editorial",
    name="Vox Editorial",
    background=(244, 239, 228),
    background_alt=(232, 224, 208),
    ink=(22, 22, 22),
    muted=(92, 86, 76),
    accent=(232, 168, 32),
    accent_alt=(196, 64, 48),
    bar_track=(226, 218, 202),
    rule=(22, 22, 22),
    badge_bg=(22, 22, 22),
    badge_ink=(244, 239, 228),
    panel=(255, 252, 246),
    grid=(214, 206, 190),
    palette=(
        (196, 64, 48),
        (32, 92, 140),
        (36, 122, 96),
        (196, 132, 36),
        (108, 68, 140),
        (48, 48, 48),
        (176, 84, 64),
        (20, 120, 148),
        (140, 92, 48),
        (72, 108, 64),
    ),
    serif_display=True,
    paper=False,
    halftone=False,
    vignette=0.08,
    grain_default=0.10,
    kicker="EXPLAINER  ·  HISTORICAL SERIES",
)

PARCHMENT_ATLAS = Theme(
    id="parchment-atlas",
    name="Parchment Atlas",
    background=(226, 210, 176),
    background_alt=(210, 190, 150),
    ink=(62, 42, 24),
    muted=(112, 84, 52),
    accent=(140, 52, 36),
    accent_alt=(48, 84, 92),
    bar_track=(206, 186, 148),
    rule=(92, 64, 36),
    badge_bg=(92, 48, 28),
    badge_ink=(236, 220, 188),
    panel=(234, 220, 188),
    grid=(188, 164, 124),
    palette=(
        (140, 52, 36),
        (48, 84, 92),
        (92, 108, 52),
        (156, 108, 44),
        (84, 56, 92),
        (64, 72, 80),
        (120, 72, 48),
        (36, 92, 84),
        (108, 80, 40),
        (80, 64, 48),
    ),
    serif_display=True,
    paper=True,
    halftone=False,
    vignette=0.22,
    grain_default=0.16,
    kicker="ATLAS PLATE  ·  CARTOGRAPHIC RECORD",
)

NEWSPAPER_PRINT = Theme(
    id="newspaper-print",
    name="Newspaper Print",
    background=(236, 232, 222),
    background_alt=(220, 216, 206),
    ink=(18, 18, 18),
    muted=(78, 76, 72),
    accent=(168, 28, 28),
    accent_alt=(18, 18, 18),
    bar_track=(210, 206, 196),
    rule=(18, 18, 18),
    badge_bg=(168, 28, 28),
    badge_ink=(244, 240, 232),
    panel=(244, 240, 232),
    grid=(190, 186, 176),
    palette=(
        (28, 28, 28),
        (168, 28, 28),
        (64, 64, 64),
        (112, 36, 36),
        (48, 48, 48),
        (92, 92, 92),
        (140, 40, 40),
        (36, 36, 36),
        (80, 32, 32),
        (56, 56, 56),
    ),
    serif_display=True,
    paper=True,
    halftone=True,
    vignette=0.05,
    grain_default=0.20,
    kicker="THE DAILY LEDGER  ·  LATE EDITION",
)

DARK_DOC = Theme(
    id="dark-doc",
    name="Dark Documentary",
    background=(11, 13, 16),
    background_alt=(18, 22, 28),
    ink=(236, 230, 218),
    muted=(186, 180, 166),
    accent=(214, 168, 74),
    accent_alt=(196, 92, 64),
    bar_track=(32, 36, 44),
    rule=(214, 168, 74),
    badge_bg=(214, 168, 74),
    badge_ink=(18, 16, 12),
    panel=(20, 24, 30),
    grid=(42, 48, 58),
    palette=(
        (214, 168, 74),
        (92, 156, 196),
        (196, 92, 64),
        (120, 176, 132),
        (176, 132, 196),
        (220, 220, 214),
        (232, 140, 84),
        (84, 176, 176),
        (196, 164, 112),
        (148, 164, 188),
    ),
    serif_display=True,
    paper=False,
    halftone=False,
    vignette=0.38,
    grain_default=0.14,
    kicker="DOCUMENTARY UNIT  ·  NIGHT DESK",
)

THEMES: dict[str, Theme] = {
    theme.id: theme
    for theme in (VOX_EDITORIAL, PARCHMENT_ATLAS, NEWSPAPER_PRINT, DARK_DOC)
}
THEME_IDS = tuple(THEMES)


def get_theme(theme_id: str) -> Theme:
    key = (theme_id or "").strip().lower()
    if key not in THEMES:
        known = ", ".join(THEME_IDS)
        raise KeyError(f"Unknown theme '{theme_id}'. Choose one of: {known}")
    return THEMES[key]


def series_color(theme: Theme, index: int, override: str | None = None) -> tuple[int, int, int]:
    if override:
        return parse_color(override)
    return theme.palette[index % len(theme.palette)]


def parse_color(value: str) -> tuple[int, int, int]:
    text = value.strip()
    if text.startswith("#"):
        text = text[1:]
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        raise ValueError(f"Invalid color '{value}'")
    return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)
