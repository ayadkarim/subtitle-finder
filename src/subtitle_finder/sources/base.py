"""Source contract."""

from __future__ import annotations

from dataclasses import dataclass

from ..http import Fetcher
from ..models import SearchLink, SearchQuery, SourceOutcome


@dataclass(frozen=True)
class SourceInfo:
    name: str
    display_name: str
    homepage: str
    mode: str  # "live" (parsed) or "links" (documented search URLs only)
    needs_key: bool
    languages: str
    quality_field: str
    note: str


class BaseSource:
    info: SourceInfo

    def search(self, query: SearchQuery, fetch: Fetcher, limit: int) -> SourceOutcome:
        raise NotImplementedError

    def links(self, query: SearchQuery) -> list[SearchLink]:
        return []
