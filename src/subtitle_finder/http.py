"""Minimal, polite HTTP fetching using only the standard library.

The fetcher is a plain callable ``(url) -> str`` so tests can inject a
mock and run with no network at all.
"""

from __future__ import annotations

import urllib.error
import urllib.request
from collections.abc import Callable

Fetcher = Callable[[str], str]

USER_AGENT = "subtitle-finder/0.1.0 (local CLI; public subtitle search; no API key)"
MAX_BYTES = 5 * 1024 * 1024


class SourceError(Exception):
    """A source could not be read (network, HTTP status, or bad payload)."""


def make_fetcher(timeout: float = 15.0) -> Fetcher:
    """Build the real network fetcher."""

    def fetch(url: str) -> str:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read(MAX_BYTES + 1)
        except urllib.error.HTTPError as exc:
            raise SourceError(f"HTTP {exc.code} from {url}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise SourceError(f"Could not reach {url}: {exc}") from exc
        if len(raw) > MAX_BYTES:
            raise SourceError(f"Response from {url} exceeded {MAX_BYTES} bytes; skipped.")
        return raw.decode("utf-8", errors="replace")

    return fetch
