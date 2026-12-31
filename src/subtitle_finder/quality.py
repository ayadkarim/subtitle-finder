"""Release-quality extraction from subtitle/release names.

"Quality" here means the *video release* a subtitle was timed for
(``1080p``, ``BluRay``, ``WEB-DL`` …), which is what determines sync.
It is NOT a judgement of translation quality — no source exposes that
reliably, and this tool never invents a rating it did not read.
"""

from __future__ import annotations

import re

# Ordered best-first for display; score is only used for sorting ties.
_QUALITY_TAGS: tuple[tuple[str, str, int], ...] = (
    (r"\b2160p\b|\b4k\b|\buhd\b", "2160p", 60),
    (r"\b1080p\b", "1080p", 50),
    (r"\b720p\b", "720p", 40),
    (r"\b480p\b", "480p", 20),
    (r"\bblu-?ray\b|\bbdrip\b|\bbrrip\b|\bremux\b", "BluRay", 30),
    (r"\bweb-?dl\b", "WEB-DL", 28),
    (r"\bweb-?rip\b", "WEBRip", 24),
    (r"\bhdtv\b", "HDTV", 18),
    (r"\bdvd-?rip\b|\bdvd\b", "DVDRip", 12),
    (r"\bhd-?cam\b|\bcam\b|\bts\b|\bhdts\b", "CAM/TS", 2),
)

_COMPILED = tuple((re.compile(p, re.IGNORECASE), label, score) for p, label, score in _QUALITY_TAGS)

UNKNOWN_QUALITY = "unknown"


def extract_quality(text: str | None) -> tuple[str, int]:
    """Return ``(label, score)`` for a release/subtitle name.

    ``label`` combines the resolution and source tags actually present,
    e.g. ``"1080p BluRay"``; ``"unknown"`` when the name carries none.
    """
    if not text:
        return UNKNOWN_QUALITY, 0
    # Release names use dots/underscores as separators; normalise so the
    # word-boundary patterns above can match.
    normalised = re.sub(r"[._]+", " ", text)
    labels: list[str] = []
    score = 0
    for pattern, label, tag_score in _COMPILED:
        if pattern.search(normalised):
            if label not in labels:
                labels.append(label)
            score += tag_score
    if not labels:
        return UNKNOWN_QUALITY, 0
    return " ".join(labels), score


def normalise_quality_label(raw: str | None, fallback_text: str | None = None) -> tuple[str, int]:
    """Normalise a quality string a source already provides (e.g. SubDL).

    Falls back to extracting tags from ``fallback_text`` when the source
    value is empty or a generic bucket such as ``"Other"``.
    """
    if raw and raw.strip().lower() not in ("other", "unknown", ""):
        label, score = extract_quality(raw)
        if label != UNKNOWN_QUALITY:
            return label, score
        return raw.strip(), 1
    return extract_quality(fallback_text)
