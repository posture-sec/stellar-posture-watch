#!/usr/bin/env python3
"""Validate one Last updated line containing a UTC minute and a reason.

Exit 0 for a valid timestamp; exit 2 for an unreadable file or invalid line.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

EXPECTED = "Last updated: YYYY-MM-DDTHH:MMZ (nonempty reason)"
LINE = re.compile(r"Last updated: ([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}Z) \((.*)\)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=Path("ROADMAP.md"))
    path = parser.parse_args(argv).path
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        print(
            f"check_last_updated: {path}:1: cannot read file ({exc}); expected {EXPECTED}",
            file=sys.stderr,
        )
        return 2
    candidates = [
        (number, line) for number, line in enumerate(lines, 1) if line.startswith("Last updated:")
    ]
    if len(candidates) != 1:
        numbers = ", ".join(str(number) for number, _ in candidates) or "1"
        print(
            f"check_last_updated: {path}:{numbers}: expected exactly one {EXPECTED}",
            file=sys.stderr,
        )
        return 2
    number, line = candidates[0]
    match = LINE.fullmatch(line)
    valid = match is not None and bool(match[2].strip())
    if valid:
        assert match is not None
        try:
            datetime.strptime(match[1], "%Y-%m-%dT%H:%MZ")
        except ValueError:
            valid = False
    if not valid:
        print(f"check_last_updated: {path}:{number}: expected {EXPECTED}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
