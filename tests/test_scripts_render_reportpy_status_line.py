#!/usr/bin/env python3
"""Focused boundary tests for status_line() in scripts/render_report.py (issue #249)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import render_report  # noqa: E402


class TestStatusLine(unittest.TestCase):
    """Pin boundary and representative behaviour of render_report.status_line()."""

    def test_zero_open_zero_accepted_zero_accounts_unchanged(self) -> None:
        counts = {"open": 0, "high": 0, "warn": 0, "accepted": 0}
        line = render_report.status_line(counts, read=0, asked=0, baseline=False, changed=False)
        self.assertEqual(
            line,
            "No findings open across 0 accounts read, unchanged since the previous run.\n",
        )

    def test_zero_open_with_accepted_and_single_account_baseline(self) -> None:
        counts = {"open": 0, "high": 0, "warn": 0, "accepted": 3}
        line = render_report.status_line(counts, read=1, asked=1, baseline=True, changed=False)
        self.assertEqual(
            line,
            "This run establishes the baseline: No findings open among 3 accepted in the policy"
            " across 1 account read.\n",
        )

    def test_singular_finding_and_singular_account_changed(self) -> None:
        counts = {"open": 1, "high": 1, "warn": 0, "accepted": 0}
        line = render_report.status_line(counts, read=1, asked=1, baseline=False, changed=True)
        self.assertEqual(
            line,
            "Posture changed since the previous run: 1 finding open (1 high, 0 warn)"
            " across 1 account read.\n",
        )

    def test_plural_findings_with_accepted_and_plural_accounts_unchanged(self) -> None:
        counts = {"open": 2, "high": 1, "warn": 1, "accepted": 1}
        line = render_report.status_line(counts, read=2, asked=2, baseline=False, changed=False)
        self.assertEqual(
            line,
            "2 findings open (1 high, 1 warn), 1 accepted in the policy across 2 accounts read,"
            " unchanged since the previous run.\n",
        )

    def test_partial_read_boundaries_append_of_asked_about(self) -> None:
        counts = {"open": 0, "high": 0, "warn": 0, "accepted": 0}
        cases = [
            (0, 2, "across 0 accounts read of 2 asked about"),
            (1, 3, "across 1 account read of 3 asked about"),
            (2, 3, "across 2 accounts read of 3 asked about"),
        ]
        for read, asked, expected_tail in cases:
            with self.subTest(read=read, asked=asked):
                line = render_report.status_line(
                    counts, read=read, asked=asked, baseline=False, changed=False
                )
                self.assertEqual(
                    line,
                    f"No findings open {expected_tail}, unchanged since the previous run.\n",
                )

    def test_baseline_takes_precedence_over_changed(self) -> None:
        counts = {"open": 1, "high": 0, "warn": 1, "accepted": 0}
        line = render_report.status_line(counts, read=2, asked=2, baseline=True, changed=True)
        self.assertEqual(
            line,
            "This run establishes the baseline: 1 finding open (0 high, 1 warn)"
            " across 2 accounts read.\n",
        )

    def test_representative_changed_posture_with_partial_accounts_and_accepted(self) -> None:
        counts = {"open": 3, "high": 2, "warn": 1, "accepted": 2}
        line = render_report.status_line(counts, read=2, asked=3, baseline=False, changed=True)
        self.assertEqual(
            line,
            "Posture changed since the previous run: 3 findings open (2 high, 1 warn),"
            " 2 accepted in the policy across 2 accounts read of 3 asked about.\n",
        )

    def test_representative_unchanged_dogfood_posture(self) -> None:
        counts = {"open": 1, "high": 1, "warn": 0, "accepted": 0}
        line = render_report.status_line(counts, read=2, asked=3, baseline=False, changed=False)
        self.assertEqual(
            line,
            "1 finding open (1 high, 0 warn) across 2 accounts read of 3 asked about,"
            " unchanged since the previous run.\n",
        )


if __name__ == "__main__":
    unittest.main()
