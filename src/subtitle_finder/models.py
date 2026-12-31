"""Data model shared by every source."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .languages import Language


@dataclass(frozen=True)
class SearchQuery:
    title: str
    languages: tuple[Language, ...]
    year: int | None = None
    season: int | None = None
    episode: int | None = None

    def search_text(self) -> str:
        """Free-text query sent to sources, e.g. ``Dune Part Two 2024``."""
        parts = [self.title.strip()]
        if self.year:
            parts.append(str(self.year))
        if self.season is not None:
            episode = f"E{self.episode:02d}" if self.episode is not None else ""
            parts.append(f"S{self.season:02d}{episode}")
        return " ".join(p for p in parts if p)


@dataclass
class SubtitleResult:
    """One subtitle found on one source. Every field is read, not guessed."""

    source: str
    title: str
    language_code: str
    language_label: str
    quality: str
    quality_score: int = 0
    release: str | None = None
    page_url: str | None = None
    download_url: str | None = None
    downloads: int | None = None
    hearing_impaired: bool | None = None
    framerate: float | None = None
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class SearchLink:
    """A documented search URL for a source that cannot be queried key-less."""

    source: str
    language_code: str
    language_label: str
    url: str
    note: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class SourceOutcome:
    """Results, links and warnings produced by a single source."""

    source: str
    results: list[SubtitleResult] = field(default_factory=list)
    links: list[SearchLink] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
