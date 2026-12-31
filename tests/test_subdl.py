import json
import unittest

from subtitle_finder.http import SourceError
from subtitle_finder.languages import resolve_languages
from subtitle_finder.models import SearchQuery
from subtitle_finder.sources.subdl import (
    SubDLSource,
    build_search_url,
    build_subtitle_url,
    parse_search_page,
    parse_subtitle_page,
    season_slug,
)


def next_data_page(page_props):
    payload = json.dumps({"props": {"pageProps": page_props}})
    return f'<html><script id="__NEXT_DATA__" type="application/json">{payload}</script></html>'


SEARCH_PAGE = next_data_page(
    {
        "list": [
            {
                "type": "movie",
                "sd_id": "sd999",
                "name": "Interstellar: Beyond",
                "year": 2014,
                "slug": "interstellar-beyond",
                "subtitles_count": 3,
            },
            {
                "type": "movie",
                "sd_id": "sd213724",
                "name": "Interstellar",
                "year": 2014,
                "slug": "interstellar",
                "subtitles_count": 397,
            },
        ]
    }
)


def subtitle_page(language_slug):
    return next_data_page(
        {
            "movieInfo": {"name": "Interstellar", "year": 2014},
            "subtitleSimpleParsed": {
                language_slug: {
                    "Bluray": {
                        "id": "g1",
                        "subs": [
                            {
                                "id": 1,
                                "language": language_slug,
                                "quality": "Bluray",
                                "link": "abc/interstellar.srt",
                                "title": "Interstellar 2014 1080p BluRay",
                                "releases": ["Interstellar.2014.1080p.BluRay.x264"],
                                "downloads": 1234,
                                "hi": 0,
                                "framerate": 23.976,
                            }
                        ],
                    },
                    "Webdl": {
                        "id": "g2",
                        "subs": [
                            {
                                "id": 2,
                                "language": language_slug,
                                "quality": "Webdl",
                                "link": "def/interstellar-web.srt",
                                "title": "Interstellar WEB-DL",
                                "releases": ["Interstellar.2014.WEB-DL"],
                                "downloads": 50,
                                "hi": 1,
                                "framerate": 0,
                            }
                        ],
                    },
                },
                "english": {"Bluray": {"id": "g3", "subs": [{"id": 3, "link": "x.srt"}]}},
            },
        }
    )


def make_query(**kwargs):
    return SearchQuery(
        title="Interstellar", languages=resolve_languages(None), year=2014, **kwargs
    )


class SubDLParseTests(unittest.TestCase):
    def test_urls_and_season_slug(self):
        self.assertEqual(
            build_search_url(make_query()), "https://subdl.com/search/Interstellar%202014"
        )
        self.assertEqual(season_slug(1), "first-season")
        self.assertEqual(season_slug(4), "fourth-season")
        entry = {"sd_id": "sd1", "slug": "show"}
        query = SearchQuery(
            title="Show", languages=resolve_languages(["ar"]), season=2
        )
        self.assertEqual(
            build_subtitle_url(entry, query, query.languages[0]),
            "https://subdl.com/subtitle/sd1/show/second-season/arabic",
        )

    def test_parse_search_page(self):
        entries = parse_search_page(SEARCH_PAGE)
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[1]["slug"], "interstellar")

    def test_missing_next_data_is_loud_error(self):
        with self.assertRaises(SourceError):
            parse_search_page("<html>no data</html>")

    def test_parse_subtitle_page(self):
        query = make_query()
        results = parse_subtitle_page(
            subtitle_page("arabic"),
            "https://subdl.com/subtitle/sd213724/interstellar/arabic",
            query.languages[0],
            query,
        )
        self.assertEqual(len(results), 2)  # english group ignored
        self.assertEqual(results[0].language_code, "ar")
        self.assertEqual(results[0].quality, "BluRay")
        self.assertEqual(results[0].downloads, 1234)
        self.assertEqual(
            results[0].download_url, "https://dl.subdl.com/subtitle/abc/interstellar.srt"
        )
        self.assertTrue(results[1].hearing_impaired)


class SubDLSearchTests(unittest.TestCase):
    def test_search_with_mock_fetcher(self):
        def fake_fetch(url):
            if "/search/" in url:
                return SEARCH_PAGE
            if url.endswith("/arabic"):
                return subtitle_page("arabic")
            if url.endswith("/kurdish"):
                return subtitle_page("kurdish")
            raise AssertionError(f"unexpected URL {url}")

        outcome = SubDLSource(max_titles=1).search(make_query(), fake_fetch, limit=20)
        codes = sorted(r.language_code for r in outcome.results)
        self.assertEqual(codes, ["ar", "ar", "ckb", "ckb"])
        kurdish = [r for r in outcome.results if r.language_code == "ckb"][0]
        self.assertTrue(any("generic 'Kurdish'" in n for n in kurdish.notes))

    def test_failure_becomes_warning_with_links(self):
        def failing_fetch(url):
            raise SourceError("down")

        outcome = SubDLSource().search(make_query(), failing_fetch, limit=20)
        self.assertEqual(outcome.results, [])
        self.assertTrue(outcome.warnings)
        self.assertTrue(outcome.links)


if __name__ == "__main__":
    unittest.main()
