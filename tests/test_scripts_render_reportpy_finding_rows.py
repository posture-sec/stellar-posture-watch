"""Issue #244: pin boundary behaviour of render_report.finding_rows."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import render_report  # noqa: E402

ACCOUNT_A = "GAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAWHF"
ACCOUNT_B = "GBQHXYDEJD6NEIUQ5NYDBVNTRCACJXMLO32JUQHBGO524NMVYOMIN5CP"
FP_A = "a" * 64
FP_B = "b" * 64
FP_C = "c" * 64


def _finding(
    *,
    severity: str = "high",
    rule: str = "acct-missing",
    account: str = ACCOUNT_A,
    fingerprint: str = FP_A,
    message: str = "account not found",
) -> render_report.Finding:
    return {
        "account": account,
        "fingerprint": fingerprint,
        "message": message,
        "rule": rule,
        "severity": severity,
    }


class TestFindingRows(unittest.TestCase):
    """Focused boundary and contract tests for render_report.finding_rows."""

    def test_empty_list_returns_none_sentinel(self) -> None:
        self.assertEqual(render_report.finding_rows([]), "None.\n")

    def test_single_finding_renders_header_and_truncated_fingerprint(self) -> None:
        result = render_report.finding_rows([_finding()])
        expected = (
            "| Severity | Rule | Account | Fingerprint | Message |\n"
            "| --- | --- | --- | --- | --- |\n"
            f"| high | `acct-missing` | `{ACCOUNT_A}` | `{FP_A[:12]}` | account not found |\n"
        )
        self.assertEqual(result, expected)

    def test_multiple_findings_sorted_by_severity_then_rule_account_fingerprint(self) -> None:
        findings = [
            _finding(severity="warn", rule="a-rule", account=ACCOUNT_A, fingerprint=FP_A),
            _finding(severity="high", rule="z-rule", account=ACCOUNT_B, fingerprint=FP_B),
            _finding(severity="high", rule="a-rule", account=ACCOUNT_B, fingerprint=FP_C),
            _finding(severity="high", rule="a-rule", account=ACCOUNT_A, fingerprint=FP_B),
            _finding(severity="high", rule="a-rule", account=ACCOUNT_A, fingerprint=FP_A),
        ]
        lines = render_report.finding_rows(findings).splitlines()
        self.assertEqual(len(lines), 7)
        data_rows = lines[2:]
        self.assertIn(f"| high | `a-rule` | `{ACCOUNT_A}` | `{FP_A[:12]}` |", data_rows[0])
        self.assertIn(f"| high | `a-rule` | `{ACCOUNT_A}` | `{FP_B[:12]}` |", data_rows[1])
        self.assertIn(f"| high | `a-rule` | `{ACCOUNT_B}` | `{FP_C[:12]}` |", data_rows[2])
        self.assertIn(f"| high | `z-rule` | `{ACCOUNT_B}` | `{FP_B[:12]}` |", data_rows[3])
        self.assertIn(f"| warn | `a-rule` | `{ACCOUNT_A}` | `{FP_A[:12]}` |", data_rows[4])

    def test_empty_message_keeps_five_cells(self) -> None:
        lines = render_report.finding_rows([_finding(message="")]).splitlines()
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[2].count("|"), 6)
        self.assertTrue(lines[2].endswith("|  |"))

    def test_hostile_strings_are_escaped_within_single_row(self) -> None:
        hostile = _finding(
            rule="rule|pipe`tick",
            account="acct|@all",
            message="line1\r\nline2 | @all *bold* [link](https://example.test)",
        )
        lines = render_report.finding_rows([hostile]).splitlines()
        self.assertEqual(len(lines), 3)
        row = lines[2]
        self.assertEqual(row.replace(r"\|", "").count("|"), 6)
        self.assertIn(r"`rule\|pipe&#96;tick`", row)
        self.assertIn(r"`acct\|@&#8203;all`", row)
        self.assertIn("@&#8203;all", row)
        self.assertNotIn("@all", row)
        self.assertIn("line1 line2", row)


if __name__ == "__main__":
    unittest.main()
