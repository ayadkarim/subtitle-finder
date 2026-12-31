import unittest

from subtitle_finder.http import SourceError
from subtitle_finder.languages import resolve_languages
from subtitle_finder.models import SearchQuery
from subtitle_finder.sources.subtitlecat import (
    SubtitleCatSource,
    build_search_url,
    parse_detail_page,
    parse_search_page,
)

SEARCH_HTML = """
<html><body><table class="sub-table"><tbody>
<tr><td><a href="subs/1459/Interstellar.2014.1080p.BluRay.x264.html">
Interstellar.2014.1080p.BluRay.x264</a></td><td>English</td></tr>
<tr><td><a href="subs/1460/Interstellar.2014.720p.WEB-DL.html">
Interstellar.2014.720p.WEB-DL</a></td><td>English</td></tr>
<tr><td><a href="subs/1459/Interstellar.2014.1080p.BluRay.x264.html">dup</a></td></tr>
<tr><td><a href="/index.php?search=other">not a release</a></td></tr>
</tbody></table></body></html>
"""

DETAIL_HTML = """
<html><body>
<a id="download_en" href="/subs/1459/Interstellar.2014.1080p.BluRay.x264-en.srt">Download English</a>
<a id="download_ar" href="/subs/1459/Interstellar.2014.1080p.BluRay.x264-ar.srt">Download Arabic</a>
<a href="subs/1459/Interstellar.2014.1080p.BluRay.x264-kurdish.srt">Kurdish</a>
<a href="/subs/1459/Interstellar.2014.1080p.BluRay.x264-fr.srt">French</a>
<a href="/subs/1459/readme.txt">not a subtitle</a>
</body></html>
"""


def make_query(**kwargs):
    return SearchQuery(
        title="Interstellar", languages=resolve_languages(None), year=2014, **kwargs
    )


class SubtitleCatParseTests(unittest.TestCase):
    def test_search_url(self):
        self.assertEqual(
            build_search_url(make_query()),
            "https://www.subtitlecat.com/index.php?search=Interstellar+2014",
        )

    def test_parse_search_page_dedupes(self):
        releases = parse_search_page(SEARCH_HTML)
        self.assertEqual(len(releases), 2)
        self.assertTrue(releases[0][1].endswith("Interstellar.2014.1080p.BluRay.x264.html"))

    def test_parse_detail_page_filters_languages(self):
        results = parse_detail_page(
            DETAIL_HTML,
            "https://www.subtitlecat.com/subs/1459/x.html",
            "Interstellar.2014.1080p.BluRay.x264",
            resolve_languages(None),
        )
        self.assertEqual([r.language_code for r in results], ["ar", "ckb"])
        self.assertEqual(results[0].quality, "1080p BluRay")
        self.assertTrue(results[0].download_url.endswith("-ar.srt"))
        # Generic-Kurdish honesty note must travel with the result.
        self.assertTrue(any("generic 'Kurdish'" in n for n in results[1].notes))


class SubtitleCatSearchTests(unittest.TestCase):
    def test_search_with_mock_fetcher(self):
        pages = {}

        def fake_fetch(url):
            pages[url] = pages.get(url, 0) + 1
            if "index.php?search=" in url:
                return SEARCH_HTML
            return DETAIL_HTML

        outcome = SubtitleCatSource().search(make_query(), fake_fetch, limit=20)
        self.assertEqual(len(outcome.results), 4)  # ar+ckb from each release
        self.assertTrue(outcome.links)
        self.assertEqual(outcome.warnings, [])

    def test_network_failure_becomes_warning_not_crash(self):
        def failing_fetch(url):
            raise SourceError("boom")

        outcome = SubtitleCatSource().search(make_query(), failing_fetch, limit=20)
        self.assertEqual(outcome.results, [])
        self.assertTrue(any("boom" in w for w in outcome.warnings))
        self.assertTrue(outcome.links)  # fallback links still offered


if __name__ == "__main__":
    unittest.main()
