"""Issue #247: pin boundary behaviour of render_report.account_status."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import render_report  # noqa: E402


class TestAccountStatus(unittest.TestCase):
    """Focused boundary and contract tests for render_report.account_status."""

    def test_empty_account_dict_returns_read(self) -> None:
        self.assertEqual(render_report.account_status({}), "read")

    def test_missing_true_returns_not_found(self) -> None:
        self.assertEqual(
            render_report.account_status({"missing": True}),
            "not found on this endpoint",
        )

    def test_missing_non_true_values_are_not_treated_as_missing(self) -> None:
        for val in (False, None, 1, "true", ["yes"]):
            with self.subTest(missing=val):
                self.assertEqual(render_report.account_status({"missing": val}), "read")

    def test_skipped_non_empty_string_returns_not_read_with_reason(self) -> None:
        self.assertEqual(
            render_report.account_status({"skipped": "network mismatch"}),
            "not read: network mismatch",
        )

    def test_skipped_empty_or_non_string_returns_read(self) -> None:
        for val in ("", None, False, True, 0, 123, ["reason"]):
            with self.subTest(skipped=val):
                self.assertEqual(render_report.account_status({"skipped": val}), "read")

    def test_missing_takes_precedence_over_skipped(self) -> None:
        self.assertEqual(
            render_report.account_status({"missing": True, "skipped": "timeout"}),
            "not found on this endpoint",
        )


if __name__ == "__main__":
    unittest.main()
