"""OpenSubtitles — documented search links only (no key-less API).

OpenSubtitles' current REST API (api.opensubtitles.com) requires a
developer ``Api-Key`` header on every request, and its terms require one
key per application. Shipping someone else's key, or asking users to paste
their own, would break the "no keys" promise of this tool — so instead it
generates the public website search link per language and tells the user
exactly which language filter to pick there. Nothing is scraped and no
download quota is consumed.
"""

from __future__ import annotations

from urllib.parse import quote

from ..http import Fetcher
from ..models import SearchLink, SearchQuery, SourceOutcome
from .base import BaseSource, SourceInfo

BASE = "https://www.opensubtitles.com"


def build_search_url(query: SearchQuery) -> str:
    return f"{BASE}/en/search-all/q-{quote(query.search_text())}"


class OpenSubtitlesSource(BaseSource):
    info = SourceInfo(
        name="opensubtitles",
        display_name="OpenSubtitles",
        homepage=BASE,
        mode="links",
        needs_key=False,
        languages="Arabic (ar); Kurdish (ku) bucket — Sorani (ckb) not distinguished",
        quality_field="Shown on the site per release; not read by this tool",
        note="REST API requires a developer Api-Key, so this source is link-only by design.",
    )

    def links(self, query: SearchQuery) -> list[SearchLink]:
        links: list[SearchLink] = []
        for lang in query.languages:
            note = (
                "Open the link, then filter Language = "
                f"{lang.name_en} ({lang.opensubtitles_code}) and pick the "
                "release matching your file. The OpenSubtitles REST API "
                "needs a developer Api-Key, so this tool does not query it."
            )
            if lang.generic_bucket_note:
                note += " " + lang.generic_bucket_note
            links.append(
                SearchLink(
                    source=self.info.name,
                    language_code=lang.code,
                    language_label=lang.label,
                    url=build_search_url(query),
                    note=note,
                )
            )
        return links

    def search(self, query: SearchQuery, fetch: Fetcher, limit: int) -> SourceOutcome:
        # Deliberately no network call: see module docstring.
        return SourceOutcome(source=self.info.name, links=self.links(query))
