"""Allow ``python -m author_persona``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
