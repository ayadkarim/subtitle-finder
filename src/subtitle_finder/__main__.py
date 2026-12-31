"""Allow ``python -m subtitle_finder``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
