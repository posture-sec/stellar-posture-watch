#!/usr/bin/env python3
"""Focused boundary tests for RUN_ANY in scripts/check_action.py (issue #190).

`RUN_ANY` answers one question for `check()`: does this step body contain a `run:` key at all?
It is the gate that decides whether the `shell:` rule applies, and it is intentionally looser
than `RUN_BLOCK` and `RUN_INLINE` together: the block form, the inline form and a bare `run:`
with the command on the next line all count. A pattern that required four spaces would let a
`run:` block at another depth pass without a `shell:`, and one that accepted `run:` at column
zero would report a `shell:` refusal against a line that is not a step key.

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


class TestRunAnyAccepts(unittest.TestCase):
    def test_one_space_before_the_key_is_the_boundary(self) -> None:
        found = check_action.RUN_ANY.fullmatch(" run:")
        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(found.group(0), " run:")
        self.assertEqual(found.groups(), ())

    def test_the_key_must_be_indented_by_at_least_one_whitespace(self) -> None:
        rejected = {"column zero": "run:", "dash then key": "- run:", "no key": " "}
        for label, value in rejected.items():
            with self.subTest(label):
                self.assertIsNone(check_action.RUN_ANY.match(value))

    def test_any_indent_depth_and_any_whitespace_kind_is_accepted(self) -> None:
        for prefix in (" ", "\t", "      ", "\t\t", " \t "):
            with self.subTest(repr(prefix)):
                self.assertIsNotNone(check_action.RUN_ANY.fullmatch(f"{prefix}run:"))

    def test_every_run_form_counts_as_a_run(self) -> None:
        # The block form, the inline form and the bare key all have to reach the shell: rule.
        accepted = [
            "      run: |",
            "      run: |-",
            "      run: echo hi",
            "      run: | # comment",
            "      run:",
        ]
        for value in accepted:
            with self.subTest(value):
                self.assertIsNotNone(check_action.RUN_ANY.match(value))

    def test_the_whitespace_class_lets_a_newline_supply_the_indent(self) -> None:
        # A leading newline satisfies `\s+`. `check()` reads one line at a time, so this string
        # never reaches the pattern from a file; the test pins the class, not the caller.
        self.assertIsNotNone(check_action.RUN_ANY.fullmatch("\nrun:"))

    def test_every_shipped_step_that_runs_a_command_is_matched(self) -> None:
        lines = (ROOT / "action.yml").read_text(encoding="utf-8").splitlines()
        runs = [line for line in lines if check_action.RUN_ANY.match(line)]
        self.assertTrue(runs, "action.yml has no run: line to check")
        # Each step that carries a run: also carries a shell:, which is the rule this gate
        # guards; if the gate stopped matching, that pairing would go unchecked.
        self.assertGreaterEqual(len(runs), len([line for line in lines if "run: |" in line]))


class TestRunAnyRejects(unittest.TestCase):
    def test_lookalike_keys_and_other_casing_are_rejected(self) -> None:
        rejected = [
            "  runs:",
            "  run :",
            "  RUN:",
            "  run",
            "  runner:",
            "  # run:",
            "  shell: bash",
            "  with:",
        ]
        for value in rejected:
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.RUN_ANY.match(value))

    def test_a_comment_or_text_before_the_key_is_rejected(self) -> None:
        for value in ("  # run: echo hi", "  x run:", "  - run: echo hi"):
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.RUN_ANY.match(value))

    def test_the_pattern_is_case_sensitive_and_not_multiline(self) -> None:
        self.assertEqual(check_action.RUN_ANY.flags & re.IGNORECASE, 0)
        self.assertEqual(check_action.RUN_ANY.flags & re.MULTILINE, 0)


class TestRunAnyAnchoring(unittest.TestCase):
    def test_match_and_search_are_anchored_at_the_start_of_the_string(self) -> None:
        self.assertIsNone(check_action.RUN_ANY.match("x run:"))
        self.assertIsNone(check_action.RUN_ANY.search("x run:"))

    def test_search_does_not_find_a_run_key_after_a_newline(self) -> None:
        # Not MULTILINE: `search` never finds a `run:` on a later line of a body, and `check()`
        # passes one line at a time precisely because of that.
        self.assertIsNone(check_action.RUN_ANY.search("name: audit\n      run: echo hi"))

    def test_only_the_key_is_matched_so_fullmatch_refuses_a_command(self) -> None:
        self.assertIsNotNone(check_action.RUN_ANY.match("  run: echo hi"))
        self.assertIsNone(check_action.RUN_ANY.fullmatch("  run: echo hi"))
        self.assertIsNotNone(check_action.RUN_ANY.match("  run:"))
        self.assertIsNotNone(check_action.RUN_ANY.fullmatch("  run:"))


if __name__ == "__main__":
    unittest.main()
