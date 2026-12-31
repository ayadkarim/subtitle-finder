"""Orchestration: run sources, de-duplicate, rank, and shape the report."""

from __future__ import annotations

from .http import Fetcher, make_fetcher
from .models import SearchLink, SearchQuery, SubtitleResult
from .sources import build_sources


def _dedupe(results: list[SubtitleResult]) -> list[SubtitleResult]:
    seen: set[tuple[str, str, str]] = set()
    unique: list[SubtitleResult] = []
    for result in results:
        key = (
            result.source,
            result.language_code,
            result.download_url or result.page_url or result.title,
        )
        if key in seen:
            continue
        seen.add(key)
        unique.append(result)
    return unique


def _rank(results: list[SubtitleResult], query: SearchQuery) -> list[SubtitleResult]:
    language_order = {lang.code: i for i, lang in enumerate(query.languages)}
    return sorted(
        results,
        key=lambda r: (
            language_order.get(r.language_code, 99),
            -(r.downloads or 0),
            -r.quality_score,
            r.source,
            r.title.lower(),
        ),
    )


def run_search(
    query: SearchQuery,
    *,
    source_names: list[str] | None = None,
    limit: int = 20,
    links_only: bool = False,
    timeout: float = 15.0,
    fetcher: Fetcher | None = None,
) -> dict:
    """Run a search and return a JSON-ready report dict.

    With ``links_only=True`` no network request is made at all; only the
    documented search link per source/language is generated.
    """
    sources = build_sources(source_names)
    fetch = fetcher or make_fetcher(timeout=timeout)
    results: list[SubtitleResult] = []
    links: list[SearchLink] = []
    warnings: list[str] = []
    per_source: dict[str, dict] = {}

    for source in sources:
        if links_only:
            outcome_links = source.links(query)
            links.extend(outcome_links)
            per_source[source.info.name] = {
                "mode": source.info.mode,
                "results": 0,
                "links": len(outcome_links),
                "warnings": [],
            }
            continue
        outcome = source.search(query, fetch, limit)
        results.extend(outcome.results)
        links.extend(outcome.links)
        warnings.extend(outcome.warnings)
        per_source[source.info.name] = {
            "mode": source.info.mode,
            "results": len(outcome.results),
            "links": len(outcome.links),
            "warnings": outcome.warnings,
        }

    ranked = _rank(_dedupe(results), query)[:limit]
    return {
        "query": {
            "title": query.title,
            "year": query.year,
            "season": query.season,
            "episode": query.episode,
            "languages": [lang.code for lang in query.languages],
            "search_text": query.search_text(),
        },
        "results": [r.to_dict() for r in ranked],
        "links": [link.to_dict() for link in links],
        "warnings": warnings,
        "sources": per_source,
    }
