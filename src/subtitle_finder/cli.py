"""Command-line interface.

Examples:
    subtitle-finder "Dune Part Two" --year 2024
    subtitle-finder search "Interstellar" --lang ar
    subtitle-finder "Breaking Bad" --season 1 --episode 1 --lang ckb --json
    subtitle-finder links "Oppenheimer" --year 2023
    subtitle-finder sources
"""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .languages import resolve_languages
from .models import SearchQuery
from .service import run_search
from .sources import source_infos

_COMMANDS = ("search", "links", "sources")


def _add_query_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("title", help="Movie or show title, e.g. \"Dune Part Two\"")
    parser.add_argument("--year", type=int, default=None, help="Release year, e.g. 2024")
    parser.add_argument("--season", type=int, default=None, help="Season number (TV)")
    parser.add_argument("--episode", type=int, default=None, help="Episode number (TV)")
    parser.add_argument(
        "--lang",
        action="append",
        default=None,
        metavar="LANG",
        help="ar (Arabic) or ckb (Sorani Kurdish); repeat or comma-separate. "
        "Default: both.",
    )
    parser.add_argument(
        "--source",
        action="append",
        default=None,
        metavar="SOURCE",
        help="subtitlecat, subdl or opensubtitles; repeat or comma-separate. "
        "Default: all.",
    )
    parser.add_argument("--limit", type=int, default=20, help="Max results (default 20)")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of text")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="subtitle-finder",
        description="Find Arabic and Sorani Kurdish subtitles from public, "
        "key-less sources (SubtitleCat, SubDL, OpenSubtitles links).",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    search = sub.add_parser("search", help="Search live sources + show search links")
    _add_query_arguments(search)
    search.add_argument(
        "--links-only",
        action="store_true",
        help="Make no network requests; only generate documented search links",
    )
    search.add_argument("--timeout", type=float, default=15.0, help="HTTP timeout seconds")

    links = sub.add_parser("links", help="Only generate documented search links (offline)")
    _add_query_arguments(links)

    sources = sub.add_parser("sources", help="List sources and how each one works")
    sources.add_argument("--json", action="store_true", help="Print JSON instead of text")
    return parser


def _print_report(report: dict) -> None:
    query = report["query"]
    print(f"Search: {query['search_text']}  |  languages: {', '.join(query['languages'])}")
    results = report["results"]
    if results:
        print(f"\nResults ({len(results)}):")
        for index, result in enumerate(results, 1):
            print(f"\n{index}. [{result['source']}] {result['title']}")
            print(f"   Language : {result['language_label']}")
            print(f"   Quality  : {result['quality']}")
            if result.get("release") and result["release"] != result["title"]:
                print(f"   Release  : {result['release']}")
            if result.get("downloads") is not None:
                print(f"   Downloads: {result['downloads']:,}")
            if result.get("hearing_impaired"):
                print("   HI       : yes (hearing-impaired / SDH)")
            if result.get("framerate"):
                print(f"   Framerate: {result['framerate']}")
            if result.get("download_url"):
                print(f"   Download : {result['download_url']}")
            if result.get("page_url"):
                print(f"   Page     : {result['page_url']}")
            for note in result.get("notes") or []:
                print(f"   Note     : {note}")
    else:
        print("\nNo live results. Use the documented search links below.")
    if report["links"]:
        print("\nSearch links (open in a browser):")
        for link in report["links"]:
            print(f"- [{link['source']}] {link['language_label']}: {link['url']}")
            print(f"    {link['note']}")
    if report["warnings"]:
        print("\nWarnings:")
        for warning in report["warnings"]:
            print(f"- {warning}")


def _print_sources(as_json: bool) -> None:
    infos = source_infos()
    if as_json:
        print(json.dumps([vars(info) for info in infos], ensure_ascii=False, indent=2))
        return
    for info in infos:
        print(f"{info.display_name} ({info.name}) — {info.homepage}")
        print(f"  Mode    : {info.mode} | API key needed: {'yes' if info.needs_key else 'no'}")
        print(f"  Languages: {info.languages}")
        print(f"  Quality : {info.quality_field}")
        print(f"  Note    : {info.note}\n")


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # Bare title form: `subtitle-finder "Dune" --year 2024` == `... search "Dune" ...`
    if argv and argv[0] not in _COMMANDS and not argv[0].startswith("-"):
        argv.insert(0, "search")
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 2
    if args.command == "sources":
        _print_sources(args.json)
        return 0

    try:
        languages = resolve_languages(args.lang)
    except ValueError as exc:
        parser.error(str(exc))
    if args.episode is not None and args.season is None:
        parser.error("--episode requires --season")
    if args.limit < 1:
        parser.error("--limit must be at least 1")

    query = SearchQuery(
        title=args.title,
        languages=languages,
        year=args.year,
        season=args.season,
        episode=args.episode,
    )
    try:
        report = run_search(
            query,
            source_names=args.source,
            limit=args.limit,
            links_only=(args.command == "links" or getattr(args, "links_only", False)),
            timeout=getattr(args, "timeout", 15.0),
        )
    except ValueError as exc:
        parser.error(str(exc))

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_report(report)
    # Links are always a usable outcome; only a report with neither
    # results nor links counts as failure.
    return 0 if (report["results"] or report["links"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
