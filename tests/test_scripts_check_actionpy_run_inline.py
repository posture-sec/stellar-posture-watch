#!/usr/bin/env python3
"""Focused boundary tests for RUN_INLINE in scripts/check_action.py (issue #192).

`RUN_INLINE` detects a one-line `run:` command and captures everything from its first
non-whitespace character. It is consumed today only through `run_blocks`, where the block
form is checked first, so a change to its boundaries would not be caught unless something
calls it directly.

These tests call the pattern with strings only: no file is read for the boundary cases and
nothing touches the network. Production code, escaping and the hidden state comment are
unchanged by this module; it adds no renderer input and writes no marker.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_action  # noqa: E402


class TestRunInlineAccepts(unittest.TestCase):
    def test_a_single_indented_command_is_the_minimum_boundary(self) -> None:
        found = check_action.RUN_INLINE.match(" run: x")
        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(found.group(1), "x")

    def test_whitespace_after_the_colon_is_dropped_from_the_capture(self) -> None:
        cases = [
            ("  run: echo hi", "echo hi"),
            ("  run:   echo hi", "echo hi"),
            ("  run:\techo hi", "echo hi"),
            ("  run: \t echo hi", "echo hi"),
            ("  run:echo", "echo"),
            ("  run:echo hi", "echo hi"),
        ]
        for value, expected in cases:
            with self.subTest(repr(value)):
                found = check_action.RUN_INLINE.match(value)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(1), expected)

    def test_internal_spacing_and_a_trailing_comment_are_kept(self) -> None:
        cases = [
            ("  run: echo  hi # note", "echo  hi # note"),
            ("  run: printf '%s\\n' hi", "printf '%s\\n' hi"),
        ]
        for value, expected in cases:
            with self.subTest(repr(value)):
                found = check_action.RUN_INLINE.match(value)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(1), expected)

    def test_a_command_may_start_with_punctuation_or_an_expression(self) -> None:
        cases = [
            ("  run: /bin/sh -e", "/bin/sh -e"),
            ('  run: "echo hi"', '"echo hi"'),
            ("  run: ${{ inputs.cmd }}", "${{ inputs.cmd }}"),
            ("  run: # comment", "# comment"),
        ]
        for value, expected in cases:
            with self.subTest(repr(value)):
                found = check_action.RUN_INLINE.match(value)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(1), expected)

    def test_a_block_marker_also_matches_inline_at_the_pattern_level(self) -> None:
        cases = [("  run: |", "|"), ("  run: |-", "|-"), ("  run: >", ">")]
        for value, expected in cases:
            with self.subTest(repr(value)):
                found = check_action.RUN_INLINE.match(value)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(1), expected)

    def test_fullmatch_requires_the_whole_string_without_a_trailing_newline(self) -> None:
        self.assertIsNotNone(check_action.RUN_INLINE.fullmatch("  run: echo"))
        self.assertIsNotNone(check_action.RUN_INLINE.fullmatch("  run: echo hi"))
        self.assertIsNone(check_action.RUN_INLINE.fullmatch("  run: echo\n"))
        self.assertIsNone(check_action.RUN_INLINE.fullmatch("  run: echo\n\n"))


class TestRunInlineRejects(unittest.TestCase):
    def test_an_unindented_inline_command_is_rejected(self) -> None:
        self.assertIsNone(check_action.RUN_INLINE.match("run: echo"))
        self.assertIsNone(check_action.RUN_INLINE.match("run:echo"))

    def test_a_run_key_without_a_command_is_rejected(self) -> None:
        rejected = ["  run:", "  run:   ", "  run:\t", "  run:\n"]
        for value in rejected:
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.RUN_INLINE.match(value))

    def test_other_keys_and_spellings_are_rejected(self) -> None:
        rejected = [
            "  runs: echo",
            "  run : echo",
            "  RUN: echo",
            "  # run: echo",
            "  - run: echo",
        ]
        for value in rejected:
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.RUN_INLINE.match(value))

    def test_a_multi_line_command_does_not_match(self) -> None:
        for value in ("  run: echo\necho two", "  run: echo\n two"):
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.RUN_INLINE.match(value))

    def test_an_empty_string_is_rejected(self) -> None:
        self.assertIsNone(check_action.RUN_INLINE.match(""))

    def test_the_pattern_is_case_sensitive_and_not_multiline(self) -> None:
        self.assertEqual(check_action.RUN_INLINE.flags & re.IGNORECASE, 0)
        self.assertEqual(check_action.RUN_INLINE.flags & re.MULTILINE, 0)


class TestRunInlineAnchoring(unittest.TestCase):
    def test_match_is_anchored_at_the_start(self) -> None:
        self.assertIsNone(check_action.RUN_INLINE.match("x  run: echo"))
        self.assertIsNone(check_action.RUN_INLINE.search("x  run: echo"))

    def test_search_does_not_find_the_marker_after_a_prefix(self) -> None:
        self.assertIsNone(check_action.RUN_INLINE.search("prefix  run: echo"))

    def test_match_accepts_one_trailing_newline_but_two_are_rejected(self) -> None:
        found = check_action.RUN_INLINE.match("  run: echo\n")
        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(found.group(1), "echo")
        self.assertIsNone(check_action.RUN_INLINE.match("  run: echo\n\n"))


if __name__ == "__main__":
    unittest.main()
