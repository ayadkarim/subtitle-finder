# Subtitle Finder — باحث الترجمات

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![API key](https://img.shields.io/badge/API%20key-not%20required-brightgreen)
![Dependencies](https://img.shields.io/badge/dependencies-none-lightgrey)
![Tests](https://img.shields.io/badge/tests-unittest%20(offline)-orange)

**EN:** A clean, dependency-free Python CLI that finds **Arabic** and
**Sorani Kurdish** subtitles from public, key-less sources. Every result
shows its **source, language, and release quality** — nothing is guessed,
and no pirated content is hosted, linked, or downloaded by the tool itself.

**عربي:** أداة سطر أوامر نظيفة بلغة Python وبدون أي مكتبات خارجية، تبحث عن
ترجمات **عربية** و**كوردية سوراني** من مصادر عامة لا تتطلب مفاتيح مدفوعة.
كل نتيجة توضح **المصدر واللغة وجودة الإصدار**، دون تخمين ودون أي محتوى مقرصن.

---

## Features / المزايا

- 🔎 Live search on **SubtitleCat** and **SubDL** public pages — no login, no API key.
- 🔗 Documented search links for **OpenSubtitles**, whose REST API requires a
  developer `Api-Key` (see [Sources](#sources--المصادر) for why it is link-only).
- 🏷️ Each result carries source, language, release quality
  (`1080p BluRay`, `WEB-DL`…), download count / HI flag / framerate when the
  source reports them, plus page and direct `.srt` links when available.
- 🎬 Movies and TV (`--season` / `--episode`), year filter, JSON output.
- 🧪 Fully offline unit tests (mock fetcher + HTML/JSON fixtures).
- 📦 Standard library only. Python 3.10+.

## Sources / المصادر

| Source | Mode | Key needed | Arabic | Sorani Kurdish | Quality shown |
|---|---|---|---|---|---|
| [SubtitleCat](https://www.subtitlecat.com) | Live: public HTML search (`index.php?search=…`) → release pages → `.srt` links | No | `ar` / Arabic | Generic “Kurdish” bucket mapped to `ckb` ⚠️ | Release tags parsed from the release name |
| [SubDL](https://subdl.com) | Live: public search/title pages (`__NEXT_DATA__` JSON) | No (developer API not used — it needs a key) | `AR` / arabic | `KU` / kurdish bucket mapped to `ckb` ⚠️ | SubDL quality group (Bluray/Webdl/Hdtv…) + release tags, downloads, HI, framerate |
| [OpenSubtitles](https://www.opensubtitles.com) | **Links only** — REST API mandates a developer `Api-Key` on every request, so the tool generates the public website search link instead of querying it | No (nothing is queried) | Filter `ar` on the site | Filter `ku` on the site ⚠️ | Shown on the site; not read by this tool |

> ⚠️ **Sorani honesty note / ملاحظة صريحة عن السوراني:** most subtitle sites
> expose one generic “Kurdish” bucket and do **not** distinguish Sorani
> (`ckb`) from Kurmanji. This tool requests Sorani, maps that bucket onto it,
> and attaches a warning note to every such result. Always verify the dialect
> of the file itself. — أغلب المواقع تجمع الكوردية في خانة واحدة ولا تفرّق
> السوراني عن الكرمانجي، لذلك تظهر ملاحظة تحذير مع كل نتيجة كوردية.

“Quality” means the **video release** the subtitle was timed for
(resolution/source), which decides sync. It is **not** a translation-quality
rating — no source exposes that reliably, and this tool never invents one.

## Install / التثبيت

```bash
git clone <this-repo> subtitle-finder
cd subtitle-finder
pip install -e .          # provides the `subtitle-finder` command
```

No install? Run it straight from the source tree:

```bash
PYTHONPATH=src python3 -m subtitle_finder "Dune Part Two" --year 2024
```

## Usage / الاستعمال

```bash
# Arabic + Sorani (default), all sources
subtitle-finder "Dune Part Two" --year 2024

# Arabic only
subtitle-finder search "Interstellar" --year 2014 --lang ar

# Sorani only, TV episode, JSON output
subtitle-finder "Breaking Bad" --season 1 --episode 1 --lang ckb --json

# One source only
subtitle-finder "Oppenheimer" --year 2023 --source subdl

# Offline: only generate documented search links, zero network requests
subtitle-finder links "Oppenheimer" --year 2023
subtitle-finder "Oppenheimer" --links-only

# What sources exist and how does each work?
subtitle-finder sources
```

Language aliases: `ar`, `ara`, `arabic`, `العربية` · `ckb`, `sorani`, `ku`,
`kurdish`, `کوردی` · `both`. Repeat `--lang` or comma-separate (`--lang ar,ckb`).

### Example output (illustrative) / مثال على المخرجات (توضيحي)

```text
Search: Interstellar 2014  |  languages: ar, ckb

Results (2):

1. [subdl] Interstellar 2014 1080p BluRay
   Language : Arabic (العربية, ar)
   Quality  : BluRay
   Release  : Interstellar.2014.1080p.BluRay.x264
   Downloads: 1,234
   Download : https://dl.subdl.com/subtitle/…
   Page     : https://subdl.com/subtitle/…/arabic

2. [subtitlecat] Interstellar.2014.1080p.BluRay.x264
   Language : Sorani Kurdish (کوردی سورانی, ckb)
   Quality  : 1080p BluRay
   Download : https://www.subtitlecat.com/subs/…-kurdish.srt
   Note     : Source lists this under generic 'Kurdish'; Sorani (ckb) is not
              distinguished from Kurmanji by the source — verify the dialect
              before use.

Search links (open in a browser):
- [opensubtitles] Arabic (العربية, ar): https://www.opensubtitles.com/en/search-all/q-Interstellar%202014
    Open the link, then filter Language = Arabic (ar) …
```

### JSON

`--json` prints a stable report: `query`, `results[]` (source, title,
language_code/label, quality, release, page/download URLs, downloads,
hearing_impaired, framerate, notes), `links[]`, `warnings[]`, and a
per-source summary under `sources`.

## How it works / كيف يعمل

1. **SubtitleCat:** `GET /index.php?search=<title year>` → release-page
   anchors (`subs/<id>/<release>.html`) → each release page's `.srt` anchors
   are kept only when the language is readable from the link itself
   (`id="download_ar"`, `…-ar.srt`, `…-kurdish.srt`, anchor text).
   Unknown-language links are skipped, never guessed. At most 5 release
   pages are fetched per search.
2. **SubDL:** `GET /search/<query>` → title list from the embedded
   `__NEXT_DATA__` JSON → best title(s) → `/subtitle/<id>/<slug>[/<season>]/<arabic|kurdish>`
   → subtitles grouped by quality with downloads/HI/framerate.
3. **OpenSubtitles:** link generation only (see table). No scraping, no
   quota use, no key.
4. Results are de-duplicated and ranked by requested-language order, then
   download count, then release-quality score. Any source failure becomes a
   **warning** plus fallback links — never a crash and never a fake result.

Requests are few, sequential, time-boxed, size-capped, and carry an honest
`User-Agent` identifying the tool.

## Tests / الاختبارات

Offline (mock fetcher + fixtures, no network):

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Limits & legal notes / الحدود وملاحظات قانونية

- Subtitle files belong to their uploaders/translators; this tool only
  **finds and links** them on their original sites. Respect each source's
  terms of use and your local law. No video content is involved at all.
- Public page layouts change. If SubtitleCat/SubDL redesign, live parsing
  fails **loudly** (warning + search links) instead of returning wrong data.
- SubtitleCat also offers on-site machine translation; a listed `.srt` may
  be machine-translated — the tool flags this on every SubtitleCat result.
- Sorani vs Kurmanji cannot be confirmed from generic “Kurdish” buckets
  (see the ⚠️ note above). Arabic dialect (MSA vs regional) is likewise not
  reported by sources.
- Search is title-based; exact file-hash matching (OpenSubtitles' strength)
  needs their API/account and is out of scope for a key-less tool.
- Availability of any given title/language depends entirely on the sources.

## Project layout / بنية المشروع

```text
src/subtitle_finder/
  cli.py            # argparse CLI (search / links / sources)
  service.py        # orchestration, dedupe, ranking, report
  models.py         # SearchQuery / SubtitleResult / SearchLink
  languages.py      # ar + ckb definitions, aliases, honesty notes
  quality.py        # release-quality extraction (1080p, BluRay, WEB-DL…)
  http.py           # polite stdlib fetcher (injectable for tests)
  sources/
    subtitlecat.py  # live HTML parsing
    subdl.py        # live __NEXT_DATA__ parsing
    opensubtitles.py# documented links only (API needs a key)
tests/              # offline unittest suite
```

## License / الترخيص

[MIT](LICENSE) © 2026 Subtitle Finder contributors.
