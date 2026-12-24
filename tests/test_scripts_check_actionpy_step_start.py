#!/usr/bin/env python3
"""Focused boundary tests for STEP_START in scripts/check_action.py (issue #189).

`STEP_START` is how the file is cut into steps: `step_spans` collects every line it matches and
treats each one as the first line of a step, so the body between two matches is the span that
the `run:`-without-`shell:` rule reads. A pattern that accepts five spaces starts a step in the
middle of another one's keys, and one that accepts only three starts a step on an ordinary
indented line; either way the span is wrong and the refusal names the wrong step.

These tests call the pattern with strings only. No file is read for the boundary cases and
nothing touches the network. Production code is unchanged by this module, so the renderer's
escaping and the hidden state comment are unchanged with it: this module adds no renderer input
and writes no marker.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_action  # noqa: E402


class TestStepStartAccepts(unittest.TestCase):
    def test_both_step_openers_at_four_spaces_are_the_boundary(self) -> None:
        for value in ("    - name:", "    - uses:"):
            with self.subTest(value):
                found = check_action.STEP_START.fullmatch(value)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(0), value)

    def test_text_after_the_colon_is_accepted_because_only_the_opener_is_read(self) -> None:
        accepted = [
            "    - name: Run the audit",
            "    - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
            "    - uses: ./",
            "    - name:x",
        ]
        for value in accepted:
            with self.subTest(value):
                self.assertIsNotNone(check_action.STEP_START.match(value))
                self.assertIsNone(check_action.STEP_START.fullmatch(value))

    def test_the_indent_may_be_any_four_whitespace_characters(self) -> None:
        # Four whitespace characters, not four spaces: a tab-indented file still has steps.
        for prefix in ("    ", "\t\t\t\t", " \t  ", " \t \t"):
            with self.subTest(repr(prefix)):
                found = check_action.STEP_START.fullmatch(f"{prefix}- name:")
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(0), f"{prefix}- name:")

    def test_the_indent_boundary_is_exact_on_both_sides(self) -> None:
        rejected = {
            "no indent": "- name:",
            "one space": " - name:",
            "three spaces": "   - name:",
            "five spaces": "     - name:",
            "six spaces": "      - name:",
            "eight spaces": "        - name:",
        }
        for label, value in rejected.items():
            with self.subTest(label):
                self.assertIsNone(check_action.STEP_START.match(value))

    def test_the_whitespace_class_lets_a_newline_supply_the_indent(self) -> None:
        # A blank-line prefix satisfies `\s{4}`. `step_spans` reads one line at a time, so this
        # string never reaches the pattern from a file; the test pins the class, not the caller.
        self.assertIsNotNone(check_action.STEP_START.fullmatch("\n\n\n\n- name:"))

    def test_every_step_in_the_shipped_action_starts_at_four_spaces(self) -> None:
        text = (ROOT / "action.yml").read_text(encoding="utf-8").splitlines()
        starts = [line for line in text if check_action.STEP_START.match(line)]
        self.assertTrue(starts, "action.yml has no step to check")
        for line in starts:
            with self.subTest(line):
                self.assertTrue(line.startswith("    - "))
                self.assertIn(line[len("    - ") :].split(":", 1)[0], {"name", "uses"})

    def test_no_key_line_of_a_step_is_mistaken_for_a_step(self) -> None:
        # Six-space keys (`id:`, `env:`, `with:`) and the eight-space keys under them must not
        # open a step, or a span would start inside another step's body.
        for line in ("      id: gauge", "      env:", "        TITLE: x", "        run: |"):
            with self.subTest(repr(line)):
                self.assertIsNone(check_action.STEP_START.match(line))


class TestStepStartRejects(unittest.TestCase):
    def test_other_list_item_keys_are_rejected(self) -> None:
        for key in ("run", "id", "env", "with", "shell", "if", "working-directory"):
            with self.subTest(key):
                self.assertIsNone(check_action.STEP_START.match(f"    - {key}:"))

    def test_a_longer_key_that_starts_with_an_accepted_one_is_rejected(self) -> None:
        # `- name:` is accepted exactly; the pattern has no room for `names:` or `uses-x:`.
        for value in ("    - names:", "    - uses-x:", "    - name_extra:", "    - nameX:"):
            with self.subTest(value):
                self.assertIsNone(check_action.STEP_START.match(value))

    def test_a_space_before_the_colon_is_rejected(self) -> None:
        for value in ("    - name :", "    - uses :", "    -  name:"):
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.STEP_START.match(value))

    def test_a_dash_without_a_space_and_a_non_step_dash_are_rejected(self) -> None:
        for value in ("    -name:", "    -uses:", "    - ", "    -", "    - # comment"):
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.STEP_START.match(value))

    def test_the_pattern_is_case_sensitive_and_not_multiline(self) -> None:
        self.assertEqual(check_action.STEP_START.flags & re.IGNORECASE, 0)
        self.assertEqual(check_action.STEP_START.flags & re.MULTILINE, 0)
        for value in ("    - Name:", "    - USES:", "    - NAME:"):
            with self.subTest(value):
                self.assertIsNone(check_action.STEP_START.match(value))


class TestStepStartAnchoring(unittest.TestCase):
    def test_match_and_search_are_anchored_at_the_start_of_the_string(self) -> None:
        self.assertIsNone(check_action.STEP_START.match("x    - name:"))
        self.assertIsNone(check_action.STEP_START.search("x    - name:"))

    def test_search_does_not_find_a_step_after_a_newline(self) -> None:
        # Not MULTILINE, so `^` is the start of the string: `search` never starts a step on a
        # later line. `step_spans` relies on that by passing one line at a time.
        self.assertIsNone(check_action.STEP_START.search("steps:\n    - name: audit"))
        self.assertIsNotNone(check_action.STEP_START.match("    - name: audit"))


if __name__ == "__main__":
    unittest.main()
