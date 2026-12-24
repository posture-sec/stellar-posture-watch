"""The exit-3 probe's `config:` literal names the fixture `PROBE_POLICY` names (#112)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from test_validate_inputs import PROBE_POLICY

ROOT = Path(__file__).resolve().parent.parent
SELF_CHECK = ROOT / ".github" / "workflows" / "self-check.yml"
EXPECTED = PROBE_POLICY.relative_to(ROOT).as_posix()


def probe_config(text: str) -> str:
    """The `config:` value of the step declaring `id: probe`."""
    for step in re.split(r"(?m)^      - ", text):
        if re.search(r"(?m)^\s*id:\s*probe\s*$", step):
            found = re.search(r"(?m)^\s*config:\s*(\S+)\s*$", step)
            if found:
                return found.group(1)
    raise AssertionError("no step with `id: probe` and a `config:` value")


class TestProbeFixture(unittest.TestCase):
    def test_the_workflow_and_the_python_name_the_same_file(self) -> None:
        text = SELF_CHECK.read_text(encoding="utf-8")
        value = probe_config(text)
        self.assertEqual(
            value, EXPECTED, f"self-check.yml says {value!r}, PROBE_POLICY says {EXPECTED!r}"
        )
        self.assertEqual(len(re.findall(rf"(?m)^\s*config:\s*{re.escape(value)}\s*$", text)), 1)

    def test_the_named_file_is_the_unreachable_policy(self) -> None:
        self.assertTrue(PROBE_POLICY.is_file(), EXPECTED)
        self.assertIn(
            'endpoints = ["https://horizon.invalid"]', PROBE_POLICY.read_text(encoding="utf-8")
        )

    def test_a_renamed_side_is_reported_with_both_spellings(self) -> None:
        renamed = SELF_CHECK.read_text(encoding="utf-8").replace(EXPECTED, "tests/fixtures/x.toml")
        self.assertNotEqual(probe_config(renamed), EXPECTED)


if __name__ == "__main__":
    unittest.main()
