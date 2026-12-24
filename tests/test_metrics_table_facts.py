#!/usr/bin/env python3
"""The README metrics rows for rules and dependencies are computed, not typed (issue #146).

`generate_metrics_table` takes a rule count and a dependency count and builds both rows from
them. The rule count is read from the README rule table; the dependency count scans
`scripts/*.py` imports against `sys.stdlib_module_names` and is zero today.

The rendered bytes stay what they are today: on the current tree the rule count is four and
the dependency count is zero, so `sync_readme.py --check` is still green and the README and
badges are unchanged.
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import sync_readme  # noqa: E402

START = "<!-- METRICS:START -->"
END = "<!-- METRICS:END -->"
COUNT = 7

RULE_HEADER = "| Rule | Severity | What it says |"


def rule_block(rows: int) -> str:
    body = "".join(f"| `rule-{i}` | high | a finding {i} |\n" for i in range(1, rows + 1))
    return RULE_HEADER + "\n|---|---|---|\n" + body


def make_readme(rule_rows: int = 4, metric_rules: int | None = None) -> str:
    """A README with a rule table of `rule_rows` rows and a metrics row of `metric_rules`."""
    if metric_rules is None:
        metric_rules = rule_rows
    table = sync_readme.generate_metrics_table(COUNT, metric_rules, 0)
    return "# Title\n\nbefore\n\n" + rule_block(rule_rows) + "\n" + table + "\n" + "after\n"


class TestMetricsTableFacts(unittest.TestCase):
    def setUp(self) -> None:
        stage = tempfile.TemporaryDirectory(prefix="metrics-table-facts-")
        self.addCleanup(stage.cleanup)
        self.tmp = Path(stage.name)
        self.readme = self.tmp / "README.md"
        self.data = self.tmp / "site" / "data"
        for patcher in (
            mock.patch.object(sync_readme, "README_PATH", self.readme),
            mock.patch.object(sync_readme, "DATA_DIR", self.data),
            mock.patch.object(sync_readme, "count_tests", return_value=COUNT),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_sync(self, *, check: bool) -> bool:
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            return sync_readme.sync(check=check)

    def test_generate_metrics_table_builds_both_rows_from_the_counts(self) -> None:
        table = sync_readme.generate_metrics_table(COUNT, 5, 0)
        self.assertIn(
            "| Supported Findings | **5 active rules** (`acct-*`, `flag-*`) | `action.yml` |",
            table,
        )
        self.assertIn(
            "| Runtime Footprint | **0 external dependencies** | Python standard library |",
            table,
        )

    def test_the_rule_count_is_read_from_the_readme_rule_table(self) -> None:
        self.assertEqual(sync_readme.count_rules(make_readme(5)), 5)
        self.assertEqual(sync_readme.count_rules(make_readme(4)), 4)
        real = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertEqual(sync_readme.count_rules(real), 4)

    def test_the_dependency_count_is_zero_on_the_current_tree(self) -> None:
        self.assertEqual(sync_readme.count_dependencies(), 0)

    def test_a_synced_readme_with_five_rules_says_five_active_rules(self) -> None:
        self.readme.write_text(make_readme(5, 5), encoding="utf-8", newline="")
        self.assertTrue(self.run_sync(check=False))  # create the badges first
        self.assertTrue(self.run_sync(check=True))  # now clean
        table = sync_readme.generate_metrics_table(COUNT, 5, 0)
        self.assertIn("**5 active rules**", table)

    def test_a_mismatch_between_the_rule_table_and_the_metrics_row_is_stale(self) -> None:
        # five rule rows but the metrics row still says four
        self.readme.write_text(make_readme(5, 4), encoding="utf-8", newline="")
        self.assertFalse(self.run_sync(check=True))


if __name__ == "__main__":
    unittest.main()
