#!/usr/bin/env python3
"""Hold the version contract table to the renderer's behaviour (issue #141).

`ARCHITECTURE.md` section 2 lists the Gauge report paths the renderer treats as load
bearing, with the consequence of each change. The table is a claim about code: a change
can add a refusal without touching the table, and a display-only row can drift from what
the renderer actually renders.

This module parses the table, expands the brace and comma forms in its Path column, and
then behaves as a reader:

1. A refused row, with that path removed from a fixture, makes `render_report.py` exit 2
   and name the path.
2. A display-only row, with that path removed, still renders, with the documented empty,
   zero or `(none)` value in the account or finding row.
3. Each path named under "Deliberately not load bearing" is absent from the refused set,
   and removing it from a report leaves the rendered body byte-identical.

Only a temporary directory is written; `tests/fixtures/` is never modified.
"""

from __future__ import annotations

import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARCHITECTURE = ROOT / "ARCHITECTURE.md"
RENDER = ROOT / "scripts" / "render_report.py"
PIN = "da656733fff839d5cf20f795460f4365a7254257"
FIXTURES = ROOT / "tests" / "fixtures"


class Row:
    """One parsed table row: normalised paths, whether refused, and its consequence text."""

    def __init__(self, paths: list[str], consequence: str) -> None:
        self.paths = paths
        self.consequence = consequence
        self.refused = "Refused" in consequence


def parse_contract_table(text: str) -> tuple[list[Row], list[Row]]:
    """Return (refused rows, display-only rows) from the section 2 contract table."""
    try:
        section = text.split("## 2. The version contract", 1)[1]
    except IndexError as exc:
        raise AssertionError("ARCHITECTURE.md has no section 2") from exc
    lines = section.splitlines()
    try:
        start = next(i for i, line in enumerate(lines) if line.startswith("| Path |"))
    except StopIteration as exc:
        raise AssertionError("ARCHITECTURE.md section 2 has no contract table") from exc
    rows: list[Row] = []
    for line in lines[start + 1 :]:
        if not line.startswith("|"):
            break
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells and set(cells[0]) <= {"-", " ", ":"}:
            continue
        if len(cells) != 3:
            raise AssertionError(f"unexpected contract table row: {line!r}")
        paths: list[str] = []
        for span in re.findall(r"`([^`]+)`", cells[0]):
            if "{" in span:
                prefix, rest = span.split("{", 1)
                names, suffix = rest.split("}", 1)
                for name in names.split(","):
                    paths.append(f"{prefix}{name}{suffix}")
            else:
                paths.append(span)
        if not paths:
            raise AssertionError(f"contract row names no path: {line!r}")
        rows.append(Row(paths, cells[2]))
    refused = [row for row in rows if row.refused]
    display = [row for row in rows if not row.refused]
    return refused, display


def not_load_bearing(text: str) -> list[str]:
    """The backticked paths named in the paragraph after the contract table."""
    match = re.search(r"Deliberately not load bearing:(.*?)(?:\n\s*\n|\Z)", text, re.DOTALL)
    if match is None:
        raise AssertionError("ARCHITECTURE.md has no 'Deliberately not load bearing' paragraph")
    return re.findall(r"`([^`]+)`", match.group(1))


def delete_path(node: object, parts: list[str]) -> None:
    """Remove the field a contract path names from every matching object in *node*."""
    if not parts or not isinstance(node, dict):
        return
    head = parts[0]
    if head.endswith("[]"):
        items = node.get(head[:-2])
        if isinstance(items, list):
            for item in items:
                delete_path(item, parts[1:])
        return
    if len(parts) == 1:
        node.pop(head, None)
        return
    child = node.get(head)
    if isinstance(child, dict):
        delete_path(child, parts[1:])
    elif isinstance(child, list):
        for item in child:
            delete_path(item, parts[1:])


def field_name(path: str) -> str:
    """The name the renderer is expected to print in its refusal for this path."""
    if "findings[]." in path:
        return path.rsplit("findings[].", 1)[1]
    if path.startswith("accounts[]."):
        return path[len("accounts[].") :]
    return path


def table_after(body: str, heading: str) -> tuple[list[str], list[list[str]]]:
    lines = body.splitlines()
    start = lines.index(heading)
    for index in range(start, len(lines)):
        if lines[index].startswith("| "):
            break
    else:
        return [], []
    table: list[str] = []
    for line in lines[index:]:
        if not line.startswith("|"):
            break
        table.append(line)
    header = [cell.strip() for cell in table[0].strip("|").split("|")]
    rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in table[2:]]
    return header, rows


def account_table(body: str) -> dict[str, dict[str, str]]:
    header, data = table_after(body, "## Accounts asked about")
    rows: dict[str, dict[str, str]] = {}
    for cells in data:
        if len(cells) != len(header):
            continue
        rows[cells[0].strip("`")] = dict(zip(header, cells, strict=True))
    return rows


def finding_table(body: str) -> list[dict[str, str]]:
    header, data = table_after(body, "## Current findings")
    return [dict(zip(header, cells, strict=True)) for cells in data if len(cells) == len(header)]


class Mutator(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="contract-table-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def render(
        self, report: dict, *, name: str = "report.json", exit_code: int | None = None
    ) -> tuple[int, str, str, Path]:
        report_path = self.tmp / name
        report_path.write_text(json.dumps(report), encoding="utf-8")
        out = self.tmp / (name + ".body.md")
        done = subprocess.run(
            [
                sys.executable,
                str(RENDER),
                "--report",
                str(report_path),
                "--out",
                str(out),
                "--as-of",
                "2026-11-03",
                "--config",
                "policy.toml",
                "--gauge-ref",
                PIN,
                "--exit-code",
                str(report["exit_code"] if exit_code is None else exit_code),
            ],
            capture_output=True,
            text=True,
        )
        body = out.read_text(encoding="utf-8") if out.exists() else ""
        return done.returncode, body, done.stderr, out

    def load(self, name: str) -> dict:
        return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class TestContractTable(Mutator):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = ARCHITECTURE.read_text(encoding="utf-8")
        cls.refused, cls.display = parse_contract_table(cls.text)
        cls.refused_paths = [path for row in cls.refused for path in row.paths]
        cls.display_paths = [path for row in cls.display for path in row.paths]

    def test_table_parses_into_ten_refused_and_four_display_rows(self) -> None:
        self.assertEqual(len(self.refused), 10, [row.paths for row in self.refused])
        self.assertEqual(len(self.refused_paths), 10)
        self.assertEqual(len(self.display), 4, [row.paths for row in self.display])
        self.assertEqual(
            self.display_paths,
            [
                "accounts[].findings[].message",
                "accounts[].findings[].accepted",
                "accounts[].missing",
                "accounts[].skipped",
                "accounts[].snapshot.thresholds",
                "accounts[].snapshot.signers",
                "accounts[].snapshot.balances",
                "accounts[].snapshot.flags",
                "accounts[].snapshot.home_domain",
            ],
        )

    def test_each_refused_path_makes_the_renderer_exit_2_naming_it(self) -> None:
        for path in self.refused_paths:
            with self.subTest(path=path):
                report = self.load("report-findings.json")
                delete_path(report, path.split("."))
                # accounts[].findings[].rule_id and friends need a list step for findings.
                if "findings[]" in path:
                    for account in report["accounts"]:
                        for finding in account.get("findings") or []:
                            finding.pop(field_name(path), None)
                code, body, err, out = self.render(
                    report,
                    name=f"refused-{path.replace('[', '').replace(']', '').replace('.', '-')}.json",
                    exit_code=1,
                )
                self.assertEqual(code, 2, f"{path}: expected refusal, stderr={err!r}")
                self.assertIn(
                    field_name(path), err, f"{path}: refusal did not name the field: {err!r}"
                )
                self.assertFalse(out.exists(), f"{path}: refusal left a body behind")
                self.assertEqual(body, "")

    def test_each_display_only_path_renders_the_documented_value(self) -> None:
        # message: an absent message renders empty in the finding row.
        report = self.load("report-findings.json")
        for account in report["accounts"]:
            for finding in account.get("findings") or []:
                finding.pop("message", None)
        code, body, err, _ = self.render(report, name="no-message.json")
        self.assertEqual(code, 0, err)
        rows = finding_table(body)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Message"], "")

        # accepted: removing it leaves anything not exactly true counting as open.
        report = self.load("report-findings.json")
        for account in report["accounts"]:
            for finding in account.get("findings") or []:
                finding.pop("accepted", None)
        code, body, err, _ = self.render(report, name="no-accepted.json")
        self.assertEqual(code, 0, err)
        self.assertIn("1 finding open", body)

        # missing: absence makes the account status read.
        report = self.load("report-findings.json")
        for account in report["accounts"]:
            account.pop("missing", None)
        code, body, err, _ = self.render(report, name="no-missing.json")
        self.assertEqual(code, 0, err)
        rows = account_table(body)
        self.assertTrue(rows, "no account rows rendered")
        self.assertTrue(any(row["Read"] == "read" for row in rows.values()), rows)

        # skipped: absence makes the account status read.
        report = self.load("report-network-mismatch.json")
        for account in report["accounts"]:
            account.pop("skipped", None)
        code, body, err, _ = self.render(report, name="no-skipped.json")
        self.assertEqual(code, 0, err)
        rows = account_table(body)
        self.assertTrue(any(row["Read"] == "read" for row in rows.values()), rows)

        # snapshot display fields: absent renders zero, none or (none).
        expectations = {
            "thresholds": ("Low/med/high", "0/0/0"),
            "signers": ("Signers", "0"),
            "balances": ("Balances", "0"),
            "flags": ("Flags set", "none"),
            "home_domain": ("Home domain", "(none)"),
        }
        for field, (column, expected) in expectations.items():
            with self.subTest(field=field):
                report = self.load("report-clean.json")
                for account in report["accounts"]:
                    account["snapshot"].pop(field, None)
                code, body, err, _ = self.render(report, name=f"no-{field}.json")
                self.assertEqual(code, 0, err)
                rows = account_table(body)
                self.assertEqual(len(rows), 1)
                row = next(iter(rows.values()))
                self.assertEqual(row[column], expected, row)

    def test_not_load_bearing_paths_are_absent_from_the_required_set(self) -> None:
        paths = not_load_bearing(self.text)
        self.assertEqual(
            paths,
            ["accounts[].snapshot.sequence", "sponsor", "endpoint", "balances[].*", "evidence"],
        )
        refused = set(self.refused_paths)
        named = {
            "accounts[].snapshot.sequence": "accounts[].snapshot.sequence",
            "sponsor": "accounts[].snapshot.sponsor",
            "endpoint": "accounts[].snapshot.endpoint",
            "balances[].*": "accounts[].snapshot.balances",
            "evidence": "accounts[].findings[].evidence",
        }
        for path in paths:
            self.assertNotIn(named[path], refused, f"{path} is listed as load bearing too")

    def test_removing_not_load_bearing_paths_leaves_the_body_identical(self) -> None:
        clean = self.load("report-clean.json")
        code, baseline_clean, err, _ = self.render(copy.deepcopy(clean), name="base-clean.json")
        self.assertEqual(code, 0, err)
        findings = self.load("report-findings.json")
        code, baseline_findings, err, _ = self.render(
            copy.deepcopy(findings), name="base-findings.json"
        )
        self.assertEqual(code, 0, err)

        # sequence, endpoint, sponsor and balance details are ignored by the renderer.
        mutated = copy.deepcopy(clean)
        for account in mutated["accounts"]:
            snapshot = account["snapshot"]
            snapshot.pop("sequence", None)
            snapshot.pop("endpoint", None)
            snapshot.pop("sponsor", None)
            for signer in snapshot.get("signers") or []:
                signer.pop("sponsor", None)
            snapshot["balances"] = [{} for _ in snapshot.get("balances") or []]
        code, body, err, _ = self.render(mutated, name="ignored-clean.json")
        self.assertEqual(code, 0, err)
        self.assertEqual(body, baseline_clean)

        # evidence on a finding never reaches the issue body.
        mutated = copy.deepcopy(findings)
        for account in mutated["accounts"]:
            for finding in account.get("findings") or []:
                finding.pop("evidence", None)
        code, body, err, _ = self.render(mutated, name="ignored-findings.json")
        self.assertEqual(code, 0, err)
        self.assertEqual(body, baseline_findings)


if __name__ == "__main__":
    unittest.main(verbosity=2)
