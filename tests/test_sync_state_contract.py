#!/usr/bin/env python3
"""Pin the sync state marker prefix and body limit, and cover `fit_body` (issue #108).

`BODY_LIMIT` is the ceiling of an issue body and `MARKER_PREFIX` is how a rerun recognises the
issue it wrote; changing either is a migration, not an ordinary edit. The three boundary cases
below exercise each return of `sync_issue.fit_body`: unchanged at the limit, trimmed with a
visible truncation row one character over, and the negative refusal when the heading is absent.

Nothing here edits production code or touches the network.

Run: python3 -m unittest discover -s tests -t tests
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import sync_issue  # noqa: E402

EXPECTED_BODY_LIMIT = 65_536
EXPECTED_MARKER_PREFIX = "<!-- posture-watch:state v1 "


def _finding_row(index: int, width: int = 99) -> str:
    prefix = f"| high | `rule-{index}` | `acct` | `fp` | "
    suffix = " |"
    return prefix + "m" * (width - len(prefix) - len(suffix)) + suffix


def _over_limit_findings_body(total_length: int = EXPECTED_BODY_LIMIT + 1) -> str:
    rows = [_finding_row(index) for index in range(10)]
    content = (
        "## Current findings\n\n"
        "| Severity | Rule | Account | Fingerprint | Message |\n"
        "| --- | --- | --- | --- | --- |\n"
        + "\n".join(rows)
        + "\n## Accepted\n\nNone.\n\n"
        + sync_issue.MARKER_PREFIX
        + "W10= -->\n"
    )
    filler_length = total_length - len(content)
    if filler_length < 1:
        raise AssertionError("fixture content is already longer than the requested body")
    body = "x" * (filler_length - 1) + "\n" + content
    if len(body) != total_length:
        raise AssertionError(f"fixture length {len(body)} != {total_length}")
    return body


class TestSyncStateContract(unittest.TestCase):
    def test_constants_are_pinned_as_migration_boundaries(self) -> None:
        # Changing either value is a migration: a new marker abandons the old tracking issue,
        # and a new body limit changes when long bodies are refused or trimmed.
        self.assertEqual(sync_issue.BODY_LIMIT, EXPECTED_BODY_LIMIT)
        self.assertEqual(sync_issue.MARKER_PREFIX, EXPECTED_MARKER_PREFIX)

    def test_body_exactly_at_limit_is_returned_unchanged_with_zero_count(self) -> None:
        body = "x" * EXPECTED_BODY_LIMIT
        self.assertEqual(sync_issue.fit_body(body), (body, 0))

    def test_body_one_over_limit_trims_findings_table_and_reports_the_row(self) -> None:
        body = _over_limit_findings_body(EXPECTED_BODY_LIMIT + 1)
        fitted, dropped = sync_issue.fit_body(body)
        self.assertLessEqual(len(fitted), EXPECTED_BODY_LIMIT)
        self.assertGreater(dropped, 0)
        self.assertIn(sync_issue.TRUNCATION_ROW.format(remaining=dropped), fitted)
        self.assertIn(sync_issue.MARKER_PREFIX, fitted)

    def test_body_over_limit_without_findings_header_returns_negative_count(self) -> None:
        body = "x" * (EXPECTED_BODY_LIMIT + 1)
        self.assertEqual(sync_issue.fit_body(body), (body, -1))


if __name__ == "__main__":
    unittest.main()
