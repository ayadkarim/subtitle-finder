"""SubDL (subdl.com) — public web pages, no account, no API key.

SubDL's developer API requires a key, so this tool does not call it.
Instead it reads the same public pages a browser shows:
  1. ``GET /search/<query>`` — title list embedded as ``__NEXT_DATA__`` JSON.
  2. ``GET /subtitle/<sd_id>/<slug>[/<season-slug>]/<language-slug>`` —
     subtitles grouped by language and quality, also in ``__NEXT_DATA__``,
     including download counts, release names, HI flag and framerate.
If the embedded JSON disappears (site redesign), parsing fails loudly
with a warning and the documented search link is still returned.
"""

from __future__ import annotations

import json
import re
from urllib.parse import quote

from ..http import Fetcher, SourceError
from ..languages import Language
from ..models import SearchLink, SearchQuery, SourceOutcome, SubtitleResult
from ..quality import normalise_quality_label
from .base import BaseSource, SourceInfo

BASE = "https://subdl.com"
DOWNLOAD_BASE = "https://dl.subdl.com/subtitle"

_NEXT_DATA_RE = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(?P<json>.*?)</script>',
    re.DOTALL,
)

_ORDINALS = (
    "first", "second", "third", "fourth", "fifth", "sixth", "seventh",
    "eighth", "ninth", "tenth", "eleventh", "twelfth", "thirteenth",
    "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth",
    "nineteenth", "twentieth",
)


def season_slug(season: int) -> str:
    if 1 <= season <= len(_ORDINALS):
        return f"{_ORDINALS[season - 1]}-season"
    return f"season-{season}"


def build_search_url(query: SearchQuery) -> str:
    return f"{BASE}/search/{quote(query.search_text())}"


def extract_next_data(page_html: str) -> dict:
    match = _NEXT_DATA_RE.search(page_html)
    if not match:
        raise SourceError("SubDL page has no __NEXT_DATA__ payload (layout changed?).")
    try:
        return json.loads(match.group("json"))
    except json.JSONDecodeError as exc:
        raise SourceError(f"SubDL embedded JSON could not be parsed: {exc}") from exc


def parse_search_page(page_html: str) -> list[dict]:
    """Return title entries: ``sd_id``, ``name``, ``year``, ``slug``, ``type``."""
    data = extract_next_data(page_html)
    page_props = data.get("props", {}).get("pageProps", {})
    entries = page_props.get("list") or []
    return [e for e in entries if isinstance(e, dict) and e.get("sd_id") and e.get("slug")]


def _rank_titles(entries: list[dict], query: SearchQuery) -> list[dict]:
    def score(entry: dict) -> tuple[int, int]:
        name = str(entry.get("name") or "").lower()
        wanted = query.title.strip().lower()
        name_score = 2 if name == wanted else 1 if wanted in name or name in wanted else 0
        year_score = 1 if query.year and entry.get("year") == query.year else 0
        return (name_score + year_score, int(entry.get("subtitles_count") or 0))

    return sorted(entries, key=score, reverse=True)


def build_subtitle_url(entry: dict, query: SearchQuery, lang: Language) -> str:
    url = f"{BASE}/subtitle/{entry['sd_id']}/{entry['slug']}"
    if query.season is not None:
        url += f"/{season_slug(query.season)}"
    return f"{url}/{lang.subdl_slug}"


def parse_subtitle_page(
    page_html: str, page_url: str, lang: Language, query: SearchQuery
) -> list[SubtitleResult]:
    """Extract one language's subtitles from a SubDL title page."""
    data = extract_next_data(page_html)
    page_props = data.get("props", {}).get("pageProps", {})
    movie = page_props.get("movieInfo") or {}
    groups = page_props.get("subtitleSimpleParsed") or {}
    movie_title = str(movie.get("name") or query.title)
    if movie.get("year"):
        movie_title = f"{movie_title} ({movie['year']})"

    results: list[SubtitleResult] = []
    for language_key, qualities in groups.items():
        # Keys are language slugs/names such as "arabic" / "kurdish".
        if str(language_key).strip().lower() != lang.subdl_slug:
            continue
        if not isinstance(qualities, dict):
            continue
        for quality_key, group in qualities.items():
            subs = (group or {}).get("subs") or []
            for sub in subs:
                if not isinstance(sub, dict):
                    continue
                if (
                    query.episode is not None
                    and sub.get("episode")
                    and int(sub["episode"]) != query.episode
                    and not sub.get("isFullSeason")
                ):
                    continue
                releases = [str(r) for r in (sub.get("releases") or []) if r]
                release = releases[0] if releases else (sub.get("title") or None)
                quality, score = normalise_quality_label(
                    str(quality_key), " ".join(releases + [str(sub.get("title") or "")])
                )
                link = str(sub.get("link") or "").lstrip("/")
                notes = []
                if lang.generic_bucket_note:
                    notes.append(lang.generic_bucket_note)
                if sub.get("comment"):
                    notes.append(f"Uploader comment: {sub['comment']}")
                results.append(
                    SubtitleResult(
                        source="subdl",
                        title=str(sub.get("title") or movie_title),
                        language_code=lang.code,
                        language_label=lang.label,
                        quality=quality,
                        quality_score=score,
                        release=release,
                        page_url=page_url,
                        download_url=f"{DOWNLOAD_BASE}/{link}" if link else None,
                        downloads=int(sub["downloads"]) if sub.get("downloads") is not None else None,
                        hearing_impaired=bool(sub.get("hi")) if sub.get("hi") is not None else None,
                        framerate=float(sub["framerate"]) if sub.get("framerate") else None,
                        notes=notes,
                    )
                )
    return results


class SubDLSource(BaseSource):
    info = SourceInfo(
        name="subdl",
        display_name="SubDL",
        homepage=BASE,
        mode="live",
        needs_key=False,
        languages="Arabic (AR); Kurdish (KU) bucket mapped to ckb (Sorani not distinguished)",
        quality_field="Quality group reported by SubDL (Bluray/Webdl/Hdtv…) + release tags",
        note="Public search/title pages (__NEXT_DATA__ JSON); developer API not used (it needs a key).",
    )

    def __init__(self, max_titles: int = 2) -> None:
        self.max_titles = max_titles

    def links(self, query: SearchQuery) -> list[SearchLink]:
        return [
            SearchLink(
                source=self.info.name,
                language_code=lang.code,
                language_label=lang.label,
                url=build_search_url(query),
                note=f"Pick the title, then open the {lang.name_en} section "
                "and choose the release matching your file.",
            )
            for lang in query.languages
        ]

    def search(self, query: SearchQuery, fetch: Fetcher, limit: int) -> SourceOutcome:
        outcome = SourceOutcome(source=self.info.name, links=self.links(query))
        try:
            entries = parse_search_page(fetch(build_search_url(query)))
        except SourceError as exc:
            outcome.warnings.append(f"SubDL search failed: {exc}")
            return outcome
        if not entries:
            outcome.warnings.append("SubDL returned no titles for this query.")
            return outcome
        for entry in _rank_titles(entries, query)[: self.max_titles]:
            for lang in query.languages:
                if len(outcome.results) >= limit:
                    break
                url = build_subtitle_url(entry, query, lang)
                try:
                    page_html = fetch(url)
                    outcome.results.extend(parse_subtitle_page(page_html, url, lang, query))
                except SourceError as exc:
                    outcome.warnings.append(
                        f"SubDL {lang.name_en} page failed ({url}): {exc}"
                    )
        outcome.results = outcome.results[:limit]
        if not outcome.results:
            outcome.warnings.append(
                "SubDL title page(s) checked, but no Arabic/Sorani "
                "subtitles were listed."
            )
        return outcome
