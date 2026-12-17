"""Issue #251: pin boundary behaviour of render_sarif() in scripts/render_report.py.

render_sarif() converts open findings from a Gauge report dict into a SARIF
2.1.0 payload, excluding accepted findings, deduplicating rule definitions,
mapping high/warn severities, and falling back to rule_id when message is
empty. No production code is modified; escaping and the hidden state comment
remain unchanged.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import render_report  # noqa: E402

ACCOUNT_ID = "GBQHXYDEJD6NEIUQ5NYDBVNTRCACJXMLO32JUQHBGO524NMVYOMIN5CP"
PIN = "da656733fff839d5cf20f795460f4365a7254257"


def _make_report(
    findings: list[dict[str, Any]],
    *,
    tool_version: str | None = "0.1.0-dev",
) -> dict[str, Any]:
    report: dict[str, Any] = {
        "network": "Test SDF Network ; September 2015",
        "ledger": 1,
        "accounts": [
            {
                "snapshot": {
                    "id": ACCOUNT_ID,
                    "ledger": 1,
                    "thresholds": {"low": 0, "medium": 0, "high": 0},
                    "signers": [],
                    "balances": [],
                    "flags": {},
                },
                "findings": findings,
            }
        ],
        "exit_code": 1 if findings else 0,
        "limits": "none",
    }
    if tool_version is not None:
        report["tool_version"] = tool_version
    return report


class TestRenderReportRenderSarifBoundary(unittest.TestCase):
    """Focused boundary and representative tests for render_report.render_sarif()."""

    def test_representative_high_and_warn_findings(self) -> None:
        report = _make_report(
            [
                {
                    "rule_id": "acct-missing",
                    "severity": "high",
                    "account": ACCOUNT_ID,
                    "message": "account not found on ledger",
                    "fingerprint": "a" * 64,
                },
                {
                    "rule_id": "flag-drift",
                    "severity": "warn",
                    "account": ACCOUNT_ID,
                    "message": "auth_revocable differs from policy",
                    "fingerprint": "b" * 64,
                },
            ]
        )
        sarif = render_report.render_sarif(report, PIN, "posture-sec/guage", "gauge.toml")
        self.assertEqual(sarif["$schema"], "https://json.schemastore.org/sarif-2.1.0.json")
        self.assertEqual(sarif["version"], "2.1.0")
        runs: Any = sarif["runs"]
        self.assertEqual(len(runs), 1)
        driver = runs[0]["tool"]["driver"]
        self.assertEqual(driver["name"], "stellar-gauge")
        self.assertEqual(driver["version"], "0.1.0-dev")
        self.assertEqual(driver["informationUri"], "https://github.com/posture-sec/guage")
        self.assertEqual([r["id"] for r in driver["rules"]], ["acct-missing", "flag-drift"])

        results = runs[0]["results"]
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["ruleId"], "acct-missing")
        self.assertEqual(results[0]["level"], "error")
        self.assertEqual(results[0]["message"], {"text": "account not found on ledger"})
        self.assertEqual(
            results[0]["locations"],
            [{"logicalLocations": [{"name": ACCOUNT_ID, "kind": "account"}]}],
        )
        self.assertEqual(results[1]["ruleId"], "flag-drift")
        self.assertEqual(results[1]["level"], "warning")
        self.assertEqual(results[1]["message"], {"text": "auth_revocable differs from policy"})

    def test_boundary_empty_accounts_and_missing_tool_version(self) -> None:
        report: dict[str, Any] = {
            "network": "Test SDF Network ; September 2015",
            "ledger": 0,
            "accounts": [],
            "exit_code": 0,
            "limits": "none",
        }
        sarif = render_report.render_sarif(report, PIN, "org/custom-gauge", "gauge.toml")
        runs: Any = sarif["runs"]
        driver = runs[0]["tool"]["driver"]
        self.assertEqual(driver["version"], "")
        self.assertEqual(driver["informationUri"], "https://github.com/org/custom-gauge")
        self.assertEqual(driver["rules"], [])
        self.assertEqual(runs[0]["results"], [])

    def test_boundary_empty_message_falls_back_to_rule_id(self) -> None:
        report = _make_report(
            [
                {
                    "rule_id": "flag-drift",
                    "severity": "warn",
                    "account": ACCOUNT_ID,
                    "message": "",
                    "fingerprint": "c" * 64,
                }
            ]
        )
        sarif = render_report.render_sarif(report, PIN, "posture-sec/guage", "gauge.toml")
        runs: Any = sarif["runs"]
        self.assertEqual(runs[0]["results"][0]["message"], {"text": "flag-drift"})

    def test_boundary_duplicate_rules_deduplicated_in_driver(self) -> None:
        report = _make_report(
            [
                {
                    "rule_id": "flag-drift",
                    "severity": "warn",
                    "account": ACCOUNT_ID,
                    "message": "first",
                    "fingerprint": "1" * 64,
                },
                {
                    "rule_id": "flag-drift",
                    "severity": "high",
                    "account": ACCOUNT_ID,
                    "message": "second",
                    "fingerprint": "2" * 64,
                },
            ]
        )
        sarif = render_report.render_sarif(report, PIN, "posture-sec/guage", "gauge.toml")
        runs: Any = sarif["runs"]
        self.assertEqual(len(runs[0]["tool"]["driver"]["rules"]), 1)
        self.assertEqual(runs[0]["tool"]["driver"]["rules"][0]["id"], "flag-drift")
        self.assertEqual(len(runs[0]["results"]), 2)

    def test_boundary_accepted_findings_excluded(self) -> None:
        fp_accepted = "d" * 64
        fp_open = "e" * 64
        report = _make_report(
            [
                {
                    "rule_id": "acct-missing",
                    "severity": "high",
                    "account": ACCOUNT_ID,
                    "message": "accepted finding",
                    "fingerprint": fp_accepted,
                    "accepted": True,
                },
                {
                    "rule_id": "flag-drift",
                    "severity": "warn",
                    "account": ACCOUNT_ID,
                    "message": "open finding",
                    "fingerprint": fp_open,
                    "accepted": False,
                },
            ]
        )
        sarif = render_report.render_sarif(report, PIN, "posture-sec/guage", "gauge.toml")
        runs: Any = sarif["runs"]
        self.assertEqual([r["id"] for r in runs[0]["tool"]["driver"]["rules"]], ["flag-drift"])
        self.assertEqual([r["ruleId"] for r in runs[0]["results"]], ["flag-drift"])

    def test_boundary_invalid_finding_raises_refused(self) -> None:
        report = _make_report(
            [
                {
                    "rule_id": "flag-drift",
                    "severity": "critical",
                    "account": ACCOUNT_ID,
                    "message": "bad severity",
                    "fingerprint": "f" * 64,
                }
            ]
        )
        with self.assertRaises(render_report.Refused):
            render_report.render_sarif(report, PIN, "posture-sec/guage", "gauge.toml")


if __name__ == "__main__":
    unittest.main()
