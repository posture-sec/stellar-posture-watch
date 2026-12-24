#!/usr/bin/env python3
"""Test that ARCHITECTURE.md section 7 carries one row per exit code, and that the rows are true.

Per Issue #122. The failure table in section 7 is keyed by failure, so an operator whose run
went red has to read every row to learn what `exit 2` means. The table this file reads is keyed
by code. It is compared with the one place the codes are declared, the `exit-code` output
description in `action.yml`:

1. The codes in the table equal the codes `action.yml` names.
2. Every script the table names exists under `scripts/`.
3. Code `0` is a green run and is never described as a failure.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADING = "## 7. Failure modes, and what a reader sees"
NEXT_HEADING = "## 8. "
ROW = re.compile(r"^\|\s*`(\d+)`\s*\|(.*)\|\s*$")
FAILURE_WORDS = re.compile(
    r"\b(fail|fails|failed|failure|red|error|refuse|refuses|refused)\b", re.IGNORECASE
)


def section_seven(text: str) -> str:
    start = text.index(HEADING)
    end = text.index(NEXT_HEADING, start)
    return text[start:end]


def code_rows(section: str) -> dict[int, str]:
    """The `| `N` | ... |` rows of section 7, keyed by code."""
    rows: dict[int, str] = {}
    for line in section.splitlines():
        match = ROW.match(line)
        if match:
            rows[int(match.group(1))] = match.group(2)
    return rows


def declared_codes(action_text: str) -> set[int]:
    """The codes named in the `exit-code` output description in `action.yml`."""
    match = re.search(r"^  exit-code:\n\s+description:\s*(.+)$", action_text, re.MULTILINE)
    if match is None:
        raise AssertionError("action.yml has no `exit-code` output description")
    return {int(n) for n in re.findall(r"\b([0-9])\s+[a-z]", match.group(1))}


class TestDocsExitCodes(unittest.TestCase):
    def setUp(self) -> None:
        self.rows = code_rows(section_seven((ROOT / "ARCHITECTURE.md").read_text(encoding="utf-8")))

    def test_declared_codes_are_the_four_the_action_names(self) -> None:
        action_text = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertEqual(declared_codes(action_text), {0, 1, 2, 3})

    def test_the_table_has_one_row_for_each_declared_code(self) -> None:
        action_text = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertEqual(set(self.rows), declared_codes(action_text))

    def test_every_script_the_table_names_exists(self) -> None:
        named = set(re.findall(r"`([a-z_]+\.py)`", "\n".join(self.rows.values())))
        self.assertTrue(named, "the exit code table names no script")
        missing = sorted(n for n in named if not (ROOT / "scripts" / n).is_file())
        self.assertEqual(missing, [], f"scripts named in the table but absent: {missing}")

    def test_code_zero_is_not_described_as_a_failure(self) -> None:
        self.assertIn(0, self.rows, "the table has no row for code 0")
        found = FAILURE_WORDS.findall(self.rows[0])
        self.assertEqual(found, [], f"the code 0 row uses failure words: {found}")


if __name__ == "__main__":
    unittest.main()
