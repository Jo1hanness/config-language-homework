"""Command-line entry point for the configuration-language translator."""

import sys

from .translator import TranslationError, translate


def main() -> int:
    """Read source from stdin and write XML to stdout."""
    source = sys.stdin.read()
    try:
        print(translate(source))
    except TranslationError as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
