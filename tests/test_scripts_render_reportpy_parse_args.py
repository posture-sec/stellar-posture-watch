"""Issue #252: pin boundary behaviour of parse_args() in scripts/render_report.py.

parse_args() defines the CLI contract for scripts/render_report.py, including
required arguments, defaults, integer coercion, and --fail-on choices. No
production code is modified; escaping and the hidden state comment remain
unchanged.
"""

from __future__ import annotations

import contextlib
import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import render_report  # noqa: E402

REQUIRED_ARGS = [
    "--report",
    "report.json",
    "--out",
    "body.md",
    "--as-of",
    "2026-12-17",
    "--config",
    "example/gauge.toml",
    "--gauge-ref",
    "da656733fff839d5cf20f795460f4365a7254257",
    "--exit-code",
    "1",
]


class TestRenderReportParseArgsBoundary(unittest.TestCase):
    """Focused boundary and representative tests for render_report.parse_args()."""

    def _assert_exits_2(self, argv: list[str]) -> str:
        stderr = io.StringIO()
        with (
            contextlib.redirect_stderr(stderr),
            self.assertRaises(SystemExit) as ctx,
        ):
            render_report.parse_args(argv)
        self.assertEqual(ctx.exception.code, 2)
        return stderr.getvalue()

    def test_representative_required_args_and_defaults(self) -> None:
        args = render_report.parse_args(REQUIRED_ARGS)
        self.assertEqual(args.report, "report.json")
        self.assertEqual(args.out, "body.md")
        self.assertEqual(args.previous_body, "")
        self.assertEqual(args.as_of, "2026-12-17")
        self.assertEqual(args.config, "example/gauge.toml")
        self.assertEqual(args.gauge_repo, "posture-sec/guage")
        self.assertEqual(args.gauge_ref, "da656733fff839d5cf20f795460f4365a7254257")
        self.assertEqual(args.fail_on, "high")
        self.assertEqual(args.exit_code, 1)
        self.assertEqual(args.max_state_entries, render_report.MAX_STATE_ENTRIES)
        self.assertEqual(args.summary_out, "")
        self.assertEqual(args.sarif_out, "")

    def test_representative_all_optional_args_overridden(self) -> None:
        argv = [
            *REQUIRED_ARGS,
            "--previous-body",
            "prev.md",
            "--gauge-repo",
            "org/gauge",
            "--fail-on",
            "warn",
            "--max-state-entries",
            "50",
            "--summary-out",
            "summary.json",
            "--sarif-out",
            "out.sarif",
        ]
        args = render_report.parse_args(argv)
        self.assertEqual(args.previous_body, "prev.md")
        self.assertEqual(args.gauge_repo, "org/gauge")
        self.assertEqual(args.fail_on, "warn")
        self.assertEqual(args.max_state_entries, 50)
        self.assertEqual(args.summary_out, "summary.json")
        self.assertEqual(args.sarif_out, "out.sarif")

    def test_boundary_empty_argv_exits_2(self) -> None:
        err = self._assert_exits_2([])
        self.assertIn("required", err)

    def test_boundary_each_required_flag_omitted_exits_2(self) -> None:
        for flag in ("--report", "--out", "--as-of", "--config", "--gauge-ref", "--exit-code"):
            idx = REQUIRED_ARGS.index(flag)
            trimmed = REQUIRED_ARGS[:idx] + REQUIRED_ARGS[idx + 2 :]
            with self.subTest(missing=flag):
                err = self._assert_exits_2(trimmed)
                self.assertIn(flag, err)

    def test_boundary_invalid_fail_on_choice_exits_2(self) -> None:
        err = self._assert_exits_2([*REQUIRED_ARGS, "--fail-on", "info"])
        self.assertIn("invalid choice", err)

    def test_boundary_non_integer_numeric_flags_exit_2(self) -> None:
        bad_exit = list(REQUIRED_ARGS)
        bad_exit[-1] = "not-an-int"
        self.assertIn("invalid int value", self._assert_exits_2(bad_exit))

        err = self._assert_exits_2([*REQUIRED_ARGS, "--max-state-entries", "abc"])
        self.assertIn("invalid int value", err)

    def test_boundary_zero_and_negative_integer_values_parsed(self) -> None:
        argv = [*REQUIRED_ARGS[:-1], "0", "--max-state-entries", "0"]
        args = render_report.parse_args(argv)
        self.assertEqual(args.exit_code, 0)
        self.assertEqual(args.max_state_entries, 0)

        neg_args = render_report.parse_args([*REQUIRED_ARGS, "--max-state-entries", "-1"])
        self.assertEqual(neg_args.max_state_entries, -1)

    def test_boundary_unknown_flag_exits_2(self) -> None:
        err = self._assert_exits_2([*REQUIRED_ARGS, "--does-not-exist"])
        self.assertIn("unrecognized arguments", err)


if __name__ == "__main__":
    unittest.main()
