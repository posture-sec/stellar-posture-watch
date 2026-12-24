#!/usr/bin/env python3
"""Focused boundary tests for main() in scripts/check_action.py (issue #204)."""

from __future__ import annotations

import contextlib
import io
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_action  # noqa: E402

CHECKOUT = "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1"

VALID_ACTION = f"""name: Test posture watch
description: Minimal valid composite action.

inputs:
  gauge-ref:
    description: Full commit sha.
    required: true

outputs:
  exit-code:
    description: Exit code.
    value: ${{{{ steps.audit.outputs.exit-code }}}}

runs:
  using: composite
  steps:
    - name: Fetch Gauge
      uses: {CHECKOUT}
      with:
        persist-credentials: false

    - name: Run audit
      id: audit
      shell: bash
      env:
        GAUGE_REF: ${{{{ inputs.gauge-ref }}}}
      run: |
        echo "exit-code=0" >> "$GITHUB_OUTPUT"
"""


class TestCheckActionMain(unittest.TestCase):
    """Pin boundary and representative behaviour of check_action.main()."""

    def setUp(self) -> None:
        self._directory = TemporaryDirectory()
        self.tmp = Path(self._directory.name)

    def tearDown(self) -> None:
        self._directory.cleanup()

    def _write(self, name: str, content: str) -> Path:
        path = self.tmp / name
        path.write_text(content, encoding="utf-8")
        return path

    def test_empty_argv_defaults_to_cwd_action_yml_when_valid(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            contextlib.chdir(ROOT),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            code = check_action.main([])

        self.assertEqual(code, 0)
        self.assertEqual(stdout.getvalue(), "check_action: action.yml holds its rules\n")
        self.assertEqual(stderr.getvalue(), "")

    def test_empty_argv_defaults_to_missing_action_yml_in_empty_dir(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            contextlib.chdir(self.tmp),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            code = check_action.main([])

        self.assertEqual(code, 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("  - action.yml: cannot read it", stderr.getvalue())
        self.assertIn("check_action: action.yml breaks 1 rule(s)\n", stderr.getvalue())

    def test_none_argv_reads_sys_argv(self) -> None:
        valid = self._write("valid.yml", VALID_ACTION)
        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            mock.patch.object(sys, "argv", ["check_action.py", str(valid)]),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            code = check_action.main(None)

        self.assertEqual(code, 0)
        self.assertEqual(stdout.getvalue(), f"check_action: {valid} holds its rules\n")
        self.assertEqual(stderr.getvalue(), "")

    def test_extra_argv_entries_are_ignored_in_favour_of_first(self) -> None:
        valid = self._write("valid.yml", VALID_ACTION)
        broken = self._write("broken.yml", "")
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = check_action.main([str(valid), str(broken)])

        self.assertEqual(code, 0)
        self.assertEqual(stdout.getvalue(), f"check_action: {valid} holds its rules\n")
        self.assertEqual(stderr.getvalue(), "")

    def test_empty_file_returns_exit_2_with_single_problem(self) -> None:
        empty = self._write("empty.yml", "")
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = check_action.main([str(empty)])

        self.assertEqual(code, 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(
            stderr.getvalue(),
            f"  - {empty}: is empty\ncheck_action: {empty} breaks 1 rule(s)\n",
        )

    def test_missing_file_returns_exit_2_with_cannot_read(self) -> None:
        missing = self.tmp / "does-not-exist.yml"
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = check_action.main([str(missing)])

        err = stderr.getvalue()
        self.assertEqual(code, 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn(f"  - {missing}: cannot read it", err)
        self.assertTrue(err.endswith(f"check_action: {missing} breaks 1 rule(s)\n"))

    def test_multiple_rule_violations_are_all_printed_to_stderr(self) -> None:
        broken_text = VALID_ACTION.replace(CHECKOUT, "actions/checkout@v7").replace(
            "    required: true\n", "    required: false\n"
        )
        broken = self._write("broken.yml", broken_text)
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = check_action.main([str(broken)])

        self.assertEqual(code, 2)
        self.assertEqual(stdout.getvalue(), "")
        err_lines = stderr.getvalue().splitlines()
        self.assertEqual(len(err_lines), 3)
        self.assertTrue(err_lines[0].startswith("  - "))
        self.assertTrue(err_lines[1].startswith("  - "))
        self.assertEqual(err_lines[2], f"check_action: {broken} breaks 2 rule(s)")

    def test_representative_shipped_action_returns_zero(self) -> None:
        shipped = ROOT / "action.yml"
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = check_action.main([str(shipped)])

        self.assertEqual(code, 0)
        self.assertEqual(stdout.getvalue(), f"check_action: {shipped} holds its rules\n")
        self.assertEqual(stderr.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
