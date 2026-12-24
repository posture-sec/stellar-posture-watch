#!/usr/bin/env python3
"""Test that every case count the README states equals the one the test loader derives.

Per Issue #126. `scripts/sync_readme.py` already counts the suite and writes the count into the
generated metrics row, so the number is derived once and the rest of the README is prose that
copied it by hand, and went stale. Four copies are read here and each is compared with
`count_tests()`; this file hard-codes no total, so the next test added moves the derived count and
the prose has to follow.

1. The schematic line `tests/   N cases, ...`.
2. The generated metrics row `| Unit & Action Tests | **N passing** | ... |`.
3. The `# N cases, no network` comment on the first line of the `Checks` block.
4. The `the suite passes its N cases` sentence under the `Checks` block.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from sync_readme import count_tests  # noqa: E402

README = (ROOT / "README.md").read_text(encoding="utf-8")


def only_number(pattern: str, what: str) -> int:
    found = re.findall(pattern, README, re.MULTILINE)
    if len(found) != 1:
        raise AssertionError(f"expected exactly one {what} in README.md, found {len(found)}")
    return int(found[0])


class TestReadmeCaseCount(unittest.TestCase):
    def test_every_stated_case_count_equals_the_derived_count(self) -> None:
        derived = count_tests()
        stated = {
            "schematic `tests/` line": only_number(r"^tests/\s+(\d+) cases", "schematic line"),
            "metrics row": only_number(
                r"^\| Unit & Action Tests \| \*\*(\d+) passing\*\*", "metrics row"
            ),
            "`# N cases` comment": only_number(
                r"^python3 -m unittest discover .*# (\d+) cases", "Checks block comment"
            ),
            "`passes its N cases` sentence": only_number(
                r"(?i:the suite) passes its (\d+) cases", "passes-its sentence"
            ),
        }
        wrong = {name: n for name, n in stated.items() if n != derived}
        self.assertEqual(
            wrong,
            {},
            f"README.md states {wrong} but count_tests() derives {derived}",
        )


if __name__ == "__main__":
    unittest.main()
