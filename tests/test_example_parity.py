#!/usr/bin/env python3
"""The README's short workflow and `example/workflow.yml` describe the same watch step (issue #149).

The consumer workflow appears in two places: the short `with:` form inside the README's yaml
fence, and the worked example that spells out every input. Nothing compares them, so a rename
in one copy drifts silently from the other. This module reads both files as text---no YAML
parser, matching `scripts/check_action.py`---and holds them to two rules:

1. every key the README passes under the watch step exists in the example with the same value,
   so the README is a subset of the example, not a second reference;
2. every `uses:` reference the two files share is byte-identical, so the checkout pin and the
   placeholder action pin cannot drift apart.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
EXAMPLE = ROOT / "example" / "workflow.yml"

WATCH_ACTION = "posture-sec/stellar-posture-watch"

USES = re.compile(r"^\s*(?:-\s*)?uses:\s*(.*?)\s*$")
WATCH_USES = re.compile(r"^\s*(?:-\s*)?uses:\s*" + re.escape(WATCH_ACTION) + r"@")
KEY = re.compile(r"^(\s+)([a-z0-9-]+):\s*(.*?)\s*$")


def uses_refs(text: str) -> dict[str, str]:
    """Action name -> full reference for every `uses:` line in one file."""
    refs: dict[str, str] = {}
    for line in text.splitlines():
        match = USES.match(line)
        if match:
            value = match.group(1).partition(" #")[0].strip().strip("\"'")
            refs[value.split("@", 1)[0]] = value
    return refs


def watch_inputs(text: str) -> dict[str, str]:
    """The `with:` keys and values under the watch step in one file."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if not WATCH_USES.match(line):
            continue
        in_with = False
        with_indent = 0
        inputs: dict[str, str] = {}
        for follow in lines[index + 1 :]:
            stripped = follow.strip()
            if not stripped or stripped.startswith("#"):
                continue
            indent = len(follow) - len(follow.lstrip())
            if not in_with:
                if follow.lstrip().startswith("with:"):
                    in_with, with_indent = True, indent
                continue
            if indent <= with_indent:
                break
            key = KEY.match(follow)
            if key is None:
                break
            inputs[key.group(2)] = key.group(3)
        if inputs:
            return inputs
    raise AssertionError("no watch step `with:` block found")


def input_problems(readme_text: str, example_text: str) -> list[str]:
    """One message per README input the example does not carry with the same value."""
    readme = watch_inputs(readme_text)
    example = watch_inputs(example_text)
    problems: list[str] = []
    for key, value in readme.items():
        if example.get(key) != value:
            problems.append(
                f"README passes {key}={value!r} but example/workflow.yml has {example.get(key)!r}"
            )
    return problems


def pin_problems(readme_text: str, example_text: str) -> list[str]:
    """One message per shared `uses:` reference that is not byte-identical."""
    readme = uses_refs(readme_text)
    example = uses_refs(example_text)
    problems: list[str] = []
    for name in set(readme) & set(example):
        if readme[name] != example[name]:
            problems.append(
                f"`uses: {name}` differs between README.md and example/workflow.yml: "
                f"{readme[name]!r} vs {example[name]!r}"
            )
    return problems


class TestExampleParity(unittest.TestCase):
    def setUp(self) -> None:
        self.readme = README.read_text(encoding="utf-8")
        self.example = EXAMPLE.read_text(encoding="utf-8")

    def test_extractors_read_the_shapes_they_are_given(self) -> None:
        readme = (
            "```yaml\n"
            "  steps:\n"
            "    - uses: posture-sec/stellar-posture-watch@abc\n"
            "        with:\n"
            "          gauge-ref: x\n"
            "          fail-on: warn\n"
            "      - run: other\n"
            "```\n"
        )
        example = (
            "steps:\n"
            "  - uses: posture-sec/stellar-posture-watch@REPLACE-WITH-A-SHA-YOU-READ\n"
            "    with:\n"
            "      gauge-ref: x\n"
            "      fail-on: warn\n"
            '      break-build: "false"\n'
        )
        self.assertEqual(watch_inputs(readme), {"gauge-ref": "x", "fail-on": "warn"})
        self.assertEqual(
            watch_inputs(example),
            {"gauge-ref": "x", "fail-on": "warn", "break-build": '"false"'},
        )
        self.assertEqual(
            uses_refs(
                "- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1\n"
                "- uses: posture-sec/stellar-posture-watch@REPLACE-WITH-A-SHA-YOU-READ\n"
            ),
            {
                "actions/checkout": "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
                "posture-sec/stellar-posture-watch": "posture-sec/stellar-posture-watch@"
                "REPLACE-WITH-A-SHA-YOU-READ",
            },
        )

    def test_readme_inputs_are_a_subset_of_the_example(self) -> None:
        problems = input_problems(self.readme, self.example)
        self.assertEqual(
            problems,
            [],
            f"README inputs are not matched by example/workflow.yml: {problems}",
        )

    def test_shared_uses_refs_are_byte_identical(self) -> None:
        problems = pin_problems(self.readme, self.example)
        self.assertEqual(
            problems,
            [],
            f"shared `uses:` references differ: {problems}",
        )

    def test_renaming_fail_on_in_the_example_only_is_a_problem(self) -> None:
        mutated = self.example.replace("fail-on: warn", "fail-on: error")
        problems = input_problems(self.readme, mutated)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("fail-on", problems[0])
        self.assertRegex(problems[0], r"^README passes fail-on=")

    def test_changing_the_readme_checkout_pin_alone_is_a_problem(self) -> None:
        mutated = self.readme.replace(
            "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
            "actions/checkout@" + "a" * 40,
        )
        problems = pin_problems(mutated, self.example)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("actions/checkout", problems[0])


if __name__ == "__main__":
    unittest.main()
