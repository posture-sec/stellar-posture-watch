#!/usr/bin/env python3
"""Tests for the gate row label in `scripts/roadmap_progress.py`."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import roadmap_progress  # noqa: E402


def roadmap_with_gates(gates: list[str]) -> str:
    lines = [
        "# ROADMAP: scratch",
        "",
        "### Phase 0: Ground work",
        "",
        "- [x] **0.1** First task.",
        "",
        *gates,
        "",
        roadmap_progress.START,
        roadmap_progress.END,
        "",
    ]
    return "\n".join(lines)


class TestGateRowLabel(unittest.TestCase):
    def gate_row(self, gates: list[str]) -> tuple[roadmap_progress.Count, str]:
        rows, readiness = roadmap_progress.counts(roadmap_with_gates(gates))
        gate_row = next(row for row in rows if row.key == "Gates")
        return gate_row, roadmap_progress.render(rows, readiness)

    def test_contiguous_gates_render_a_range(self) -> None:
        gate_row, rendered = self.gate_row(
            [
                "- [x] **G1** One.",
                "- [x] **G2** Two.",
                "- [ ] **G3** Three.",
                "- [x] **G4** Four.",
                "- [ ] **G5** Five.",
            ]
        )
        self.assertEqual(gate_row.name, "G1 to G5")
        self.assertEqual(gate_row.done, 3)
        self.assertEqual(gate_row.total, 5)
        self.assertIn("| Gates | G1 to G5 | 3 | 5 | 60% |", rendered)

    def test_non_contiguous_gates_render_their_ids(self) -> None:
        gate_row, rendered = self.gate_row(
            [
                "- [x] **G1** One.",
                "- [x] **G3** Three.",
                "- [ ] **G5** Five.",
            ]
        )
        self.assertEqual(gate_row.name, "G1, G3, G5")
        self.assertEqual(gate_row.done, 2)
        self.assertEqual(gate_row.total, 3)
        self.assertIn("| Gates | G1, G3, G5 | 2 | 3 | 67% |", rendered)

    def test_empty_checklist_keeps_gates_label(self) -> None:
        gate_row, rendered = self.gate_row([])
        self.assertEqual(gate_row.name, "Gates")
        self.assertEqual(gate_row.done, 0)
        self.assertEqual(gate_row.total, 0)
        self.assertIn("| Gates | Gates | 0 | 0 | 0% |", rendered)

    def test_real_roadmap_check_exits_zero(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(REPO / "scripts" / "roadmap_progress.py"),
                "--check",
                str(REPO / "ROADMAP.md"),
            ],
            cwd=REPO,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
