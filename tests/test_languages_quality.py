import unittest

from subtitle_finder.languages import resolve_language, resolve_languages
from subtitle_finder.quality import extract_quality, normalise_quality_label


class LanguageTests(unittest.TestCase):
    def test_arabic_aliases(self):
        for alias in ("ar", "ARA", "arabic", "العربية"):
            self.assertEqual(resolve_language(alias).code, "ar")

    def test_sorani_aliases(self):
        for alias in ("ckb", "sorani", "ku", "kurdish", "کوردی"):
            self.assertEqual(resolve_language(alias).code, "ckb")

    def test_default_is_both(self):
        self.assertEqual([l.code for l in resolve_languages(None)], ["ar", "ckb"])
        self.assertEqual([l.code for l in resolve_languages(["both"])], ["ar", "ckb"])

    def test_comma_and_dedupe(self):
        langs = resolve_languages(["ar,ckb", "arabic"])
        self.assertEqual([l.code for l in langs], ["ar", "ckb"])

    def test_unknown_language_rejected(self):
        with self.assertRaises(ValueError):
            resolve_language("fr")


class QualityTests(unittest.TestCase):
    def test_release_tags(self):
        label, score = extract_quality("Dune.Part.Two.2024.1080p.WEB-DL.x264")
        self.assertEqual(label, "1080p WEB-DL")
        self.assertGreater(score, 0)

    def test_bluray_2160(self):
        label, _ = extract_quality("Movie 2160p BluRay REMUX")
        self.assertIn("2160p", label)
        self.assertIn("BluRay", label)

    def test_unknown_when_no_tags(self):
        self.assertEqual(extract_quality("Some Movie Name"), ("unknown", 0))
        self.assertEqual(extract_quality(None), ("unknown", 0))
        self.assertEqual(extract_quality(""), ("unknown", 0))

    def test_source_quality_normalised(self):
        label, _ = normalise_quality_label("Bluray", "Movie.720p")
        self.assertEqual(label, "BluRay")
        # Generic bucket falls back to release tags instead of lying.
        label, _ = normalise_quality_label("Other", "Movie.1080p.WEBRip")
        self.assertEqual(label, "1080p WEBRip")


if __name__ == "__main__":
    unittest.main()
