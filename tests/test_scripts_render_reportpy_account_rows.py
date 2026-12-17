"""Issue #245: pin boundary behaviour of render_report.account_rows."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import render_report  # noqa: E402

ACCOUNT_A = "GAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAWHF"
ACCOUNT_B = "GBQHXYDEJD6NEIUQ5NYDBVNTRCACJXMLO32JUQHBGO524NMVYOMIN5CP"


def _read_account(
    account_id: str = ACCOUNT_A,
    *,
    ledger: object = 5551541,
    thresholds: dict[str, object] | None = None,
    signers: list[object] | None = None,
    balances: list[object] | None = None,
    flags: dict[str, object] | None = None,
    home_domain: str | None = "example.org",
) -> dict[str, object]:
    snapshot: dict[str, object] = {
        "id": account_id,
        "ledger": ledger,
    }
    if thresholds is not None:
        snapshot["thresholds"] = thresholds
    if signers is not None:
        snapshot["signers"] = signers
    if balances is not None:
        snapshot["balances"] = balances
    if flags is not None:
        snapshot["flags"] = flags
    if home_domain is not None:
        snapshot["home_domain"] = home_domain
    return {"id": account_id, "snapshot": snapshot}


class TestAccountRows(unittest.TestCase):
    """Focused boundary and contract tests for render_report.account_rows."""

    def test_empty_accounts_returns_sentinel(self) -> None:
        self.assertEqual(
            render_report.account_rows({"accounts": []}),
            "The report lists no accounts.\n",
        )

    def test_representative_read_account_renders_full_row(self) -> None:
        account = _read_account(
            ACCOUNT_A,
            ledger=5551541,
            thresholds={"low": 1, "medium": 2, "high": 3},
            signers=[{"key": "s1"}, {"key": "s2"}],
            balances=[{"asset": "native"}],
            flags={
                "auth_revocable": True,
                "auth_required": True,
                "auth_immutable": False,
                "auth_clawback_enabled": 1,
            },
            home_domain="example.org",
        )
        result = render_report.account_rows({"accounts": [account]})
        expected = (
            "| Account | Ledger | Low/med/high | Signers | Balances "
            "| Flags set | Home domain | Read |\n"
            "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
            f"| `{ACCOUNT_A}` | 5551541 | 1/2/3 | 2 | 1 "
            "| `auth_required`, `auth_revocable` | example.org | read |\n"
        )
        self.assertEqual(result, expected)

    def test_read_account_missing_optional_fields_uses_defaults(self) -> None:
        account = _read_account(
            ACCOUNT_A,
            ledger=100,
            thresholds=None,
            signers=None,
            balances=None,
            flags=None,
            home_domain="",
        )
        lines = render_report.account_rows({"accounts": [account]}).splitlines()
        self.assertEqual(len(lines), 3)
        self.assertEqual(
            lines[2],
            f"| `{ACCOUNT_A}` | 100 | 0/0/0 | 0 | 0 | none | (none) | read |",
        )

    def test_unread_accounts_render_not_read_placeholders(self) -> None:
        accounts = [
            {
                "id": ACCOUNT_B,
                "missing": True,
                "snapshot": {"id": ACCOUNT_B, "ledger": "not-an-int"},
            },
            {
                "id": ACCOUNT_A,
                "skipped": "network mismatch",
                "snapshot": {"id": ACCOUNT_A, "ledger": 0},
            },
        ]
        lines = render_report.account_rows({"accounts": accounts}).splitlines()
        self.assertEqual(len(lines), 4)
        self.assertEqual(
            lines[2],
            f"| `{ACCOUNT_A}` | (not read) | - | - | - | - | - | not read: network mismatch |",
        )
        self.assertEqual(
            lines[3],
            f"| `{ACCOUNT_B}` | (not read) | - | - | - | - | - | not found on this endpoint |",
        )

    def test_accounts_are_sorted_by_snapshot_id(self) -> None:
        accounts = [
            _read_account(ACCOUNT_B, ledger=2),
            _read_account(ACCOUNT_A, ledger=1),
        ]
        lines = render_report.account_rows({"accounts": accounts}).splitlines()
        self.assertIn(f"`{ACCOUNT_A}`", lines[2])
        self.assertIn(f"`{ACCOUNT_B}`", lines[3])

    def test_hostile_domain_and_skipped_reason_stay_in_eight_cells(self) -> None:
        accounts = [
            _read_account(
                ACCOUNT_A,
                ledger=1,
                home_domain="evil.test | @all\n## Heading",
            ),
            {
                "id": ACCOUNT_B,
                "skipped": "bad | @all\nline",
                "snapshot": {"id": ACCOUNT_B},
            },
        ]
        lines = render_report.account_rows({"accounts": accounts}).splitlines()
        self.assertEqual(len(lines), 4)
        for row in lines[2:]:
            self.assertEqual(row.replace(r"\|", "").count("|"), 9)
            self.assertIn("@&#8203;all", row)
            self.assertNotIn("@all", row)

    def test_non_integer_ledger_on_read_account_raises_refused(self) -> None:
        bad = _read_account(ACCOUNT_A, ledger=True)
        with self.assertRaises(render_report.Refused):
            render_report.account_rows({"accounts": [bad]})


if __name__ == "__main__":
    unittest.main()
