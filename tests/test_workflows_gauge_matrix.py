"""`gauge-matrix.yml` compares two Gauge commits and can write nothing (#118)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
TEXT = (WORKFLOWS / "gauge-matrix.yml").read_text(encoding="utf-8")
CODE = "\n".join(line for line in TEXT.splitlines() if not line.lstrip().startswith("#"))


class TestGaugeMatrix(unittest.TestCase):
    def test_it_runs_on_dispatch_only_with_a_required_candidate(self) -> None:
        triggers = CODE.split("\non:\n")[1].split("\npermissions:")[0]
        self.assertEqual(re.findall(r"(?m)^  (\S+):", triggers), ["workflow_dispatch"])
        self.assertRegex(triggers, r"candidate:\n(        .*\n)*?        required: true")
        self.assertNotIn("default:", triggers)
        self.assertIn("^[0-9a-f]{40}$", CODE)
        self.assertNotIn("schedule:", CODE)

    def test_the_pinned_leg_matches_watch(self) -> None:
        watch = (WORKFLOWS / "watch.yml").read_text(encoding="utf-8")
        pin = re.search(r"gauge-ref: ([0-9a-f]{40})", watch)
        assert pin
        self.assertIn(f"- leg: pinned\n            gauge-ref: {pin.group(1)}\n", CODE)
        self.assertIn("- leg: candidate\n            gauge-ref: ${{ inputs.candidate }}\n", CODE)

    def test_both_legs_are_dry_runs_that_may_fail(self) -> None:
        for line in (
            "uses: ./",
            "continue-on-error: true",
            'dry-run: "true"',
            "fail-on: warn",
            "config: example/gauge.toml",
        ):
            self.assertIn(line, CODE)

    def test_it_holds_no_token_and_no_write_scope(self) -> None:
        self.assertIn("permissions:\n  contents: read\n\n", CODE)
        self.assertEqual(CODE.count("permissions:"), 1)
        self.assertNotIn("github-token", CODE)
        self.assertNotIn(": write", CODE)


if __name__ == "__main__":
    unittest.main()
