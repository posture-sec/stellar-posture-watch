#!/usr/bin/env python3
"""Tests that the ROADMAP changelog stays in non-increasing date order."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ROADMAP = REPO / "ROADMAP.md"

DATE_ROW_RE = re.compile(r"^\|\s*(\d{4}-\d{2}-\d{2})")


def changelog_dates(text: str) -> list[tuple[str, int]]:
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == "## 8. Changelog")
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("## "))
    dates: list[tuple[str, int]] = []
    for index in range(start + 1, end):
        match = DATE_ROW_RE.match(lines[index])
        if match:
            dates.append((match.group(1), index + 1))
    return dates


def order_error(text: str) -> str | None:
    previous: tuple[str, int] | None = None
    for current in changelog_dates(text):
        if previous is not None and current[0] > previous[0]:
            return (
                f"changelog rows out of order: {previous[0]} (line {previous[1]}) "
                f"before {current[0]} (line {current[1]})"
            )
        previous = current
    return None


class TestRoadmapChangelogOrder(unittest.TestCase):
    def test_real_changelog_is_non_increasing(self) -> None:
        error = order_error(ROADMAP.read_text(encoding="utf-8"))
        self.assertIsNone(error, error)

    def test_out_of_order_dates_are_named(self) -> None:
        text = "\n".join(
            [
                "## 8. Changelog",
                "",
                "| Date (UTC) | Change | Tasks |",
                "| --- | --- | --- |",
                "| 2026-11-03 | Older. | none |",
                "",
                "| 2026-11-09 | Newer. | none |",
                "",
                "## 9. Next",
            ]
        )
        error = order_error(text)
        self.assertIsNotNone(error)
        assert error is not None
        self.assertIn("2026-11-03", error)
        self.assertIn("2026-11-09", error)


if __name__ == "__main__":
    unittest.main()
