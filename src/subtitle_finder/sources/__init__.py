"""Subtitle sources. Each source is independent and key-less."""

from .base import SourceInfo
from .opensubtitles import OpenSubtitlesSource
from .subdl import SubDLSource
from .subtitlecat import SubtitleCatSource

ALL_SOURCES = (SubtitleCatSource, SubDLSource, OpenSubtitlesSource)


def source_infos() -> list[SourceInfo]:
    return [cls.info for cls in ALL_SOURCES]


def build_sources(names: list[str] | None = None):
    """Instantiate sources, optionally filtered by name (comma aware)."""
    wanted: set[str] | None = None
    if names:
        wanted = set()
        for name in names:
            for part in name.split(","):
                part = part.strip().lower()
                if part:
                    wanted.add(part)
    built = []
    for cls in ALL_SOURCES:
        if wanted is None or cls.info.name in wanted:
            built.append(cls())
    if wanted is not None:
        known = {cls.info.name for cls in ALL_SOURCES}
        unknown = wanted - known
        if unknown:
            raise ValueError(
                f"Unknown source(s): {', '.join(sorted(unknown))}. "
                f"Known: {', '.join(sorted(known))}."
            )
    return built
