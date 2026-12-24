"""Direct boundary and representative tests for check_action.check (#203)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_action  # noqa: E402

VALID_ACTION = """name: Minimal action
inputs:
  gauge-ref:
    required: true
runs:
  using: composite
  steps:
    - name: Audit
      shell: bash
      env:
        GAUGE_REF: ${{ inputs.gauge-ref }}
      run: echo audit
"""


class TestCheckActionCheck(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "action.yml"

    def test_empty_file_has_only_empty_diagnostic(self) -> None:
        self.path.write_text("", encoding="utf-8")
        self.assertEqual(check_action.check(self.path), [f"{self.path}: is empty"])

    def test_missing_file_returns_read_diagnostic(self) -> None:
        problems = check_action.check(self.path)
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith(f"{self.path}: cannot read it ("))
        self.assertIn("No such file or directory", problems[0])

    def test_invalid_utf8_returns_read_diagnostic(self) -> None:
        self.path.write_bytes(b"\xff")
        problems = check_action.check(self.path)
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith(f"{self.path}: cannot read it ("))
        self.assertIn("utf-8", problems[0])

    def test_minimal_valid_composite_has_no_problems(self) -> None:
        self.path.write_text(VALID_ACTION, encoding="utf-8")
        self.assertEqual(check_action.check(self.path), [])

    def test_whitespace_file_is_not_the_empty_file_boundary(self) -> None:
        self.path.write_text(" \n", encoding="utf-8")
        self.assertEqual(
            check_action.check(self.path),
            [
                "the inputs: block names no input, so the file is not an action",
                "gauge-ref is not declared, so nothing pins the code that gets built",
                "runs: declares no using:, so nothing in the file says what shape the runner "
                "is loading",
            ],
        )

    def test_multiple_input_rules_are_reported_in_order(self) -> None:
        text = VALID_ACTION.replace("required: true", "required: false\n    default: main")
        self.path.write_text(text, encoding="utf-8")
        self.assertEqual(
            check_action.check(self.path),
            [
                "gauge-ref must be required: true",
                "gauge-ref must have no default: a stale pin is a silent downgrade",
            ],
        )
