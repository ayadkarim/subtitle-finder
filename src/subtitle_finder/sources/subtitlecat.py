"""SubtitleCat (subtitlecat.com) — public HTML search, no login, no key.

How it works (verified against the site's public URL scheme):
  1. ``GET /index.php?search=<query>`` lists release pages as anchors
     ``subs/<id>/<release>.html``.
  2. Each release page links ready-made translations as direct ``.srt``
     anchors (often ``id="download_<lang>"`` and/or a ``-<lang>.srt``
     filename suffix).
Only ``.srt`` links whose language can be read from the link itself are
reported; unknown-language links are skipped rather than guessed.
"""

from __future__ import annotations

import html as html_lib
import re
from urllib.parse import quote_plus, unquote, urljoin

from ..http import Fetcher, SourceError
from ..languages import Language, match_source_token
from ..models import SearchLink, SearchQuery, SourceOutcome, SubtitleResult
from ..quality import extract_quality
from .base import BaseSource, SourceInfo

BASE = "https://www.subtitlecat.com"

_ANCHOR_RE = re.compile(
    r"<a\b(?P<attrs>[^>]*)>(?P<text>.*?)</a>", re.IGNORECASE | re.DOTALL
)
_HREF_RE = re.compile(r"""href\s*=\s*["'](?P<href>[^"']+)["']""", re.IGNORECASE)
_ID_RE = re.compile(r"""id\s*=\s*["'](?P<id>[^"']+)["']""", re.IGNORECASE)
_TAG_RE = re.compile(r"<[^>]+>")
_RELEASE_HREF_RE = re.compile(r"(?:^|/)subs/\d+/[^\"']+\.html$", re.IGNORECASE)


def build_search_url(query: SearchQuery) -> str:
    return f"{BASE}/index.php?search={quote_plus(query.search_text())}"


def _clean_text(raw: str) -> str:
    return html_lib.unescape(_TAG_RE.sub(" ", raw)).strip()


def _anchors(page_html: str) -> list[tuple[str, str, str]]:
    """Return ``(href, anchor_text, element_id)`` for every anchor."""
    out: list[tuple[str, str, str]] = []
    for match in _ANCHOR_RE.finditer(page_html):
        attrs = match.group("attrs")
        href_match = _HREF_RE.search(attrs)
        if not href_match:
            continue
        id_match = _ID_RE.search(attrs)
        out.append(
            (
                html_lib.unescape(href_match.group("href")).strip(),
                _clean_text(match.group("text")),
                id_match.group("id") if id_match else "",
            )
        )
    return out


def parse_search_page(page_html: str) -> list[tuple[str, str]]:
    """Return de-duplicated ``(release_title, detail_url)`` pairs."""
    seen: set[str] = set()
    releases: list[tuple[str, str]] = []
    for href, text, _element_id in _anchors(page_html):
        path = unquote(href).split("?")[0].split("#")[0]
        if not _RELEASE_HREF_RE.search(path):
            continue
        url = urljoin(BASE + "/", href)
        if url in seen:
            continue
        seen.add(url)
        title = text
        if not title:
            filename = path.rsplit("/", 1)[-1].removesuffix(".html")
            title = filename.replace("_", " ").replace(".", " ").strip()
        releases.append((title, url))
    return releases


def _language_from_srt_link(
    href: str, text: str, element_id: str, wanted: tuple[Language, ...]
) -> Language | None:
    # 1) id="download_ar" / id="download_ku" …
    if element_id.lower().startswith("download_"):
        lang = match_source_token(element_id.split("_", 1)[1], wanted)
        if lang:
            return lang
    # 2) filename suffix: "...-ar.srt", "....Arabic.srt", "..._kurdish.srt"
    filename = unquote(href).rsplit("/", 1)[-1]
    stem = re.sub(r"\.srt$", "", filename, flags=re.IGNORECASE)
    for token in re.split(r"[-._ ]+", stem)[::-1]:
        lang = match_source_token(token, wanted)
        if lang:
            return lang
        if token:  # only the trailing token(s) describe the language
            break
    # 3) anchor text naming the language, e.g. "Download Arabic"
    for token in re.split(r"[^A-Za-z\u0600-\u06FF]+", text):
        lang = match_source_token(token, wanted)
        if lang:
            return lang
    return None


def parse_detail_page(
    page_html: str,
    page_url: str,
    release_title: str,
    wanted: tuple[Language, ...],
) -> list[SubtitleResult]:
    """Extract wanted-language ``.srt`` results from a release page."""
    quality, score = extract_quality(release_title)
    results: list[SubtitleResult] = []
    seen: set[str] = set()
    for href, text, element_id in _anchors(page_html):
        if not unquote(href).lower().split("?")[0].endswith(".srt"):
            continue
        lang = _language_from_srt_link(href, text, element_id, wanted)
        if lang is None:
            continue
        download_url = urljoin(page_url, href)
        if download_url in seen:
            continue
        seen.add(download_url)
        notes = []
        if lang.generic_bucket_note:
            notes.append(lang.generic_bucket_note)
        notes.append(
            "SubtitleCat also offers on-site machine translation; check "
            "whether this file is a human translation before relying on it."
        )
        results.append(
            SubtitleResult(
                source="subtitlecat",
                title=release_title,
                language_code=lang.code,
                language_label=lang.label,
                quality=quality,
                quality_score=score,
                release=release_title,
                page_url=page_url,
                download_url=download_url,
                notes=notes,
            )
        )
    return results


def _candidate_matches(title: str, query: SearchQuery) -> bool:
    lowered = title.lower()
    if query.year and str(query.year) not in lowered:
        return False
    if query.season is not None:
        marker = f"s{query.season:02d}"
        if marker not in lowered.replace(" ", "").replace(".", "").replace("_", ""):
            # Season packs often omit the marker; only filter episodes out
            # when an episode was explicitly requested.
            if query.episode is not None:
                return False
    return True


class SubtitleCatSource(BaseSource):
    info = SourceInfo(
        name="subtitlecat",
        display_name="SubtitleCat",
        homepage=BASE,
        mode="live",
        needs_key=False,
        languages="ar; Kurdish bucket mapped to ckb (Sorani not distinguished)",
        quality_field="Release tags parsed from the release name (1080p, BluRay, WEB-DL…)",
        note="Public HTML search + release pages; no login or API key.",
    )

    def __init__(self, max_detail_pages: int = 5) -> None:
        self.max_detail_pages = max_detail_pages

    def links(self, query: SearchQuery) -> list[SearchLink]:
        return [
            SearchLink(
                source=self.info.name,
                language_code=lang.code,
                language_label=lang.label,
                url=build_search_url(query),
                note="Open the release page, then download the "
                f"{lang.name_en} .srt if listed (or use the site's translate option).",
            )
            for lang in query.languages
        ]

    def search(self, query: SearchQuery, fetch: Fetcher, limit: int) -> SourceOutcome:
        outcome = SourceOutcome(source=self.info.name, links=self.links(query))
        try:
            search_html = fetch(build_search_url(query))
        except SourceError as exc:
            outcome.warnings.append(f"SubtitleCat search failed: {exc}")
            return outcome
        releases = parse_search_page(search_html)
        if not releases:
            outcome.warnings.append(
                "SubtitleCat returned no release pages for this query "
                "(no match, or the page layout changed)."
            )
            return outcome
        candidates = [r for r in releases if _candidate_matches(r[0], query)]
        if not candidates:
            candidates = releases
            outcome.warnings.append(
                "No SubtitleCat release matched the year/season filter; "
                "showing unfiltered candidates."
            )
        for title, url in candidates[: self.max_detail_pages]:
            if len(outcome.results) >= limit:
                break
            try:
                detail_html = fetch(url)
            except SourceError as exc:
                outcome.warnings.append(f"SubtitleCat release page failed ({url}): {exc}")
                continue
            outcome.results.extend(
                parse_detail_page(detail_html, url, title, query.languages)
            )
        outcome.results = outcome.results[:limit]
        if not outcome.results:
            outcome.warnings.append(
                "SubtitleCat release pages checked, but no Arabic/Sorani "
                ".srt was listed on them."
            )
        return outcome
