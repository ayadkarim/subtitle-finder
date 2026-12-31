import io
import json
import unittest
from contextlib import redirect_stdout

from subtitle_finder.cli import main
from subtitle_finder.languages import resolve_languages
from subtitle_finder.models import SearchQuery
from subtitle_finder.service import run_search
from subtitle_finder.sources.opensubtitles import OpenSubtitlesSource, build_search_url


def make_query():
    return SearchQuery(
        title="Dune Part Two", languages=resolve_languages(None), year=2024
    )


class OpenSubtitlesLinkTests(unittest.TestCase):
    def test_link_only_and_no_network(self):
        calls = []

        def fetch(url):  # must never be called
            calls.append(url)
            return ""

        outcome = OpenSubtitlesSource().search(make_query(), fetch, limit=20)
        self.assertEqual(calls, [])
        self.assertEqual(outcome.results, [])
        self.assertEqual([l.language_code for l in outcome.links], ["ar", "ckb"])
        self.assertIn("Api-Key", outcome.links[0].note)

    def test_search_url(self):
        self.assertEqual(
            build_search_url(make_query()),
            "https://www.opensubtitles.com/en/search-all/q-Dune%20Part%20Two%202024",
        )


class ServiceTests(unittest.TestCase):
    def test_links_only_makes_no_network_calls(self):
        def exploding_fetch(url):
            raise AssertionError("network must not be used in links-only mode")

        report = run_search(make_query(), links_only=True, fetcher=exploding_fetch)
        self.assertEqual(report["results"], [])
        # 3 sources x 2 languages
        self.assertEqual(len(report["links"]), 6)
        self.assertEqual(report["query"]["languages"], ["ar", "ckb"])

    def test_unknown_source_rejected(self):
        with self.assertRaises(ValueError):
            run_search(make_query(), source_names=["nope"], links_only=True)


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main(argv)
        return code, buffer.getvalue()

    def test_links_json(self):
        code, output = self.run_cli(
            ["links", "Dune Part Two", "--year", "2024", "--lang", "ar", "--json"]
        )
        self.assertEqual(code, 0)
        report = json.loads(output)
        self.assertEqual(len(report["links"]), 3)
        self.assertTrue(all(l["language_code"] == "ar" for l in report["links"]))

    def test_bare_title_defaults_to_search_links_only(self):
        code, output = self.run_cli(["Dune Part Two", "--links-only", "--lang", "ckb"])
        self.assertEqual(code, 0)
        self.assertIn("Sorani Kurdish", output)
        self.assertIn("Search links", output)

    def test_sources_listing(self):
        code, output = self.run_cli(["sources"])
        self.assertEqual(code, 0)
        for name in ("SubtitleCat", "SubDL", "OpenSubtitles"):
            self.assertIn(name, output)


if __name__ == "__main__":
    unittest.main()
