"""Language definitions for Arabic and Sorani Kurdish subtitle search.

Important honesty note: most public subtitle sites expose a single generic
"Kurdish" bucket (``ku`` / ``kur``) and do not distinguish Sorani (``ckb``)
from Kurmanji. This tool therefore *requests* Sorani, maps the generic
Kurdish bucket onto it, and labels every such result with a note instead of
pretending the source confirmed the dialect.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    """One language the tool can search for."""

    code: str  # canonical code used by this tool: "ar" or "ckb"
    name_en: str
    name_native: str
    aliases: tuple[str, ...]
    # How each source names this language.
    subtitlecat_tokens: tuple[str, ...]
    subdl_slug: str
    opensubtitles_code: str
    generic_bucket_note: str | None = None

    @property
    def label(self) -> str:
        return f"{self.name_en} ({self.name_native}, {self.code})"


ARABIC = Language(
    code="ar",
    name_en="Arabic",
    name_native="العربية",
    aliases=("ar", "ara", "arabic", "العربية", "عربي"),
    subtitlecat_tokens=("ar", "ara", "arabic"),
    subdl_slug="arabic",
    opensubtitles_code="ar",
)

SORANI = Language(
    code="ckb",
    name_en="Sorani Kurdish",
    name_native="کوردی سورانی",
    aliases=(
        "ckb",
        "sorani",
        "kurdish",
        "ku",
        "kur",
        "کوردی",
        "سورانی",
        "كوردي",
    ),
    subtitlecat_tokens=("ckb", "ku", "kur", "kurdish", "sorani"),
    subdl_slug="kurdish",
    opensubtitles_code="ku",
    generic_bucket_note=(
        "Source lists this under generic 'Kurdish'; Sorani (ckb) is not "
        "distinguished from Kurmanji by the source — verify the dialect "
        "before use."
    ),
)

LANGUAGES: dict[str, Language] = {ARABIC.code: ARABIC, SORANI.code: SORANI}

_ALIAS_INDEX: dict[str, Language] = {}
for _lang in LANGUAGES.values():
    for _alias in _lang.aliases:
        _ALIAS_INDEX[_alias.lower()] = _lang


def resolve_language(value: str) -> Language:
    """Resolve a user-supplied alias (``ar``, ``sorani``, ``العربية`` …)."""
    key = value.strip().lower()
    if key in _ALIAS_INDEX:
        return _ALIAS_INDEX[key]
    raise ValueError(
        f"Unsupported language: {value!r}. Supported: ar (Arabic), "
        "ckb (Sorani Kurdish) and their aliases."
    )


def resolve_languages(values: list[str] | None) -> tuple[Language, ...]:
    """Resolve repeated/comma-separated ``--lang`` values, de-duplicated.

    Defaults to both Arabic and Sorani Kurdish when nothing is given.
    """
    if not values:
        return (ARABIC, SORANI)
    resolved: list[Language] = []
    for value in values:
        for part in value.split(","):
            part = part.strip()
            if not part:
                continue
            if part.lower() in ("both", "all"):
                for lang in (ARABIC, SORANI):
                    if lang not in resolved:
                        resolved.append(lang)
                continue
            lang = resolve_language(part)
            if lang not in resolved:
                resolved.append(lang)
    if not resolved:
        return (ARABIC, SORANI)
    return tuple(resolved)


def match_source_token(token: str, wanted: tuple[Language, ...]) -> Language | None:
    """Map a token found on a source page to a wanted language, or None.

    The token is compared whole (after lower-casing) so that e.g. a file
    named ``...-arabic.srt`` matches Arabic while an unrelated word that
    merely contains ``ar`` does not.
    """
    cleaned = token.strip().lower().strip("._- ")
    if not cleaned:
        return None
    for lang in wanted:
        if cleaned in lang.subtitlecat_tokens or cleaned == lang.subdl_slug:
            return lang
    return None
