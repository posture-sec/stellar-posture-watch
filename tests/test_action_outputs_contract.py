#!/usr/bin/env python3
"""Pin the action's published output names and the step each reads (issue #106).

Consumers write the output names in their own workflows, so a rename or a repointed output is a
consumer-facing interface change. This test reads `action.yml` as lines, pins the four core
outputs and their steps, also holds the shipped fifth output (`sarif-path`) so the declared set
stays exact, and proves a rename, removal or repointed `changed` fails with a message naming the
output and the expected step. Descriptions are deliberately not validated.

Run: python3 -m unittest discover -s tests -t tests
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACTION = ROOT / "action.yml"

PINNED_OUTPUTS = {
    "exit-code": "gauge",
    "changed": "write",
    "issue-number": "write",
    "report-path": "gauge",
}
SHIPPED_SARIF_OUTPUT = {"sarif-path": "render"}
EXPECTED_OUTPUTS = {**PINNED_OUTPUTS, **SHIPPED_SARIF_OUTPUT}

OUTPUTS_START = re.compile(r"^outputs:\s*$")
OUTPUT_KEY = re.compile(r"^  ([a-z0-9-]+):\s*$")
OUTPUT_VALUE = re.compile(r"^    value:\s*(\S.*?)\s*$")
STEP_REF = re.compile(r"^\$\{\{\s*steps\.([a-z0-9-]+)\.outputs\.[a-z0-9-]+\s*\}\}$")


def parse_outputs(text: str) -> dict[str, str | None]:
    """Map each output name declared under `outputs:` to the step id its value reads."""
    outputs: dict[str, str | None] = {}
    in_outputs = False
    current: str | None = None
    for line in text.splitlines():
        if OUTPUTS_START.match(line):
            in_outputs = True
            current = None
            continue
        if not in_outputs:
            continue
        if line and not line.startswith(" "):
            break
        key = OUTPUT_KEY.match(line)
        if key:
            current = key.group(1)
            outputs[current] = None
            continue
        if current is None:
            continue
        value = OUTPUT_VALUE.match(line)
        if value:
            ref = STEP_REF.match(value.group(1))
            outputs[current] = ref.group(1) if ref else value.group(1)
    return outputs


def output_problems(text: str) -> list[str]:
    """One readable problem for each missing, unexpected or wrongly bound output."""
    outputs = parse_outputs(text)
    problems: list[str] = []
    for name, expected_step in EXPECTED_OUTPUTS.items():
        if name not in outputs:
            problems.append(
                f"output {name!r} is missing; expected it to read step {expected_step!r}"
            )
        elif outputs[name] != expected_step:
            problems.append(
                f"output {name!r} must read step {expected_step!r}, got {outputs[name]!r}"
            )
    for name in sorted(set(outputs) - set(EXPECTED_OUTPUTS)):
        problems.append(
            f"unexpected output {name!r}; expected the exact set {sorted(EXPECTED_OUTPUTS)}"
        )
    return problems


class TestActionOutputsContract(unittest.TestCase):
    def setUp(self) -> None:
        self.text = ACTION.read_text(encoding="utf-8")

    def test_real_action_pins_the_four_core_outputs_and_their_steps(self) -> None:
        outputs = parse_outputs(self.text)
        core = {name: outputs.get(name) for name in PINNED_OUTPUTS}
        self.assertEqual(core, PINNED_OUTPUTS)
        self.assertEqual(set(outputs), set(EXPECTED_OUTPUTS))
        self.assertEqual(output_problems(self.text), [])

    def test_descriptions_are_not_validated(self) -> None:
        mutated = self.text.replace(
            "description: true when the open finding list differs",
            "description: a different description",
        )
        self.assertNotEqual(mutated, self.text)
        self.assertEqual(output_problems(mutated), [])

    def test_renaming_changed_fails_and_names_the_expected_step(self) -> None:
        mutated = self.text.replace("  changed:\n", "  changed-output:\n", 1)
        self.assertNotEqual(mutated, self.text)
        problems = output_problems(mutated)
        self.assertTrue(
            any("'changed'" in problem and "'write'" in problem for problem in problems)
        )
        self.assertTrue(any("'changed-output'" in problem for problem in problems))

    def test_removing_changed_fails_and_names_the_expected_step(self) -> None:
        mutated = re.sub(r"  changed:\n(?:    [^\n]*\n)+", "", self.text, count=1)
        self.assertNotEqual(mutated, self.text)
        problems = output_problems(mutated)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("'changed'", problems[0])
        self.assertIn("'write'", problems[0])

    def test_repointing_changed_to_gauge_fails_and_names_the_expected_step(self) -> None:
        mutated = self.text.replace(
            "value: ${{ steps.write.outputs.changed }}",
            "value: ${{ steps.gauge.outputs.changed }}",
        )
        self.assertNotEqual(mutated, self.text)
        problems = output_problems(mutated)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("'changed'", problems[0])
        self.assertIn("'write'", problems[0])
        self.assertIn("'gauge'", problems[0])


if __name__ == "__main__":
    unittest.main()
