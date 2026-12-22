#!/usr/bin/env python3
"""Focused boundary tests for RUN_BLOCK in scripts/check_action.py (issue #191).

`RUN_BLOCK` detects the key line that opens a literal `run: |` block and captures the
indentation before the key so `run_blocks` knows where the body ends. It is consumed today
only through `run_blocks`, so a loosened or tightened pattern would not be caught unless
something calls it directly.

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


class TestRunBlockAccepts(unittest.TestCase):
    def test_a_single_indented_block_marker_is_the_minimum_boundary(self) -> None:
        self.assertIsNotNone(check_action.RUN_BLOCK.match(" run: |"))

    def test_the_leading_indentation_is_captured_for_the_key_depth(self) -> None:
        for prefix in (" ", "  ", "    ", "\t", " \t "):
            value = f"{prefix}run: |"
            with self.subTest(repr(prefix)):
                found = check_action.RUN_BLOCK.match(value)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(1), prefix)

    def test_whitespace_between_the_colon_and_pipe_is_optional_or_repeated(self) -> None:
        accepted = ["  run:|", "  run: |", "  run:   |", "  run:\t|", "  run: \t |"]
        for value in accepted:
            with self.subTest(repr(value)):
                self.assertIsNotNone(check_action.RUN_BLOCK.match(value))

    def test_block_scalar_indicators_and_comments_after_the_pipe_are_accepted(self) -> None:
        accepted = [
            "  run: |-",
            "  run: |+",
            "  run: |2",
            "  run: |2-",
            "  run: | # comment",
            "  run: |\n",
        ]
        for value in accepted:
            with self.subTest(repr(value)):
                self.assertIsNotNone(check_action.RUN_BLOCK.match(value))

    def test_fullmatch_requires_the_marker_to_be_the_whole_string(self) -> None:
        self.assertIsNotNone(check_action.RUN_BLOCK.fullmatch("  run: |"))
        self.assertIsNone(check_action.RUN_BLOCK.fullmatch("  run: |-"))
        self.assertIsNone(check_action.RUN_BLOCK.fullmatch("  run: | # comment"))
        self.assertIsNone(check_action.RUN_BLOCK.fullmatch("  run: |\n"))


class TestRunBlockRejects(unittest.TestCase):
    def test_an_unindented_block_marker_is_rejected(self) -> None:
        self.assertIsNone(check_action.RUN_BLOCK.match("run: |"))
        self.assertIsNone(check_action.RUN_BLOCK.match("run:|"))

    def test_a_run_key_without_a_pipe_is_rejected(self) -> None:
        rejected = ["  run:", "  run:   ", "  run", "  run: echo hi", "  run:echo"]
        for value in rejected:
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.RUN_BLOCK.match(value))

    def test_a_folded_scalar_marker_is_rejected(self) -> None:
        for value in ("  run: >", "  run: >-", "  run: >+", "  run: >2"):
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.RUN_BLOCK.match(value))

    def test_an_inline_command_with_a_pipe_later_in_the_line_is_not_a_block(self) -> None:
        for value in ("  run: echo | cat", "  run: sh -c 'true'", "  run: echo hi"):
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.RUN_BLOCK.match(value))

    def test_other_keys_and_spellings_are_rejected(self) -> None:
        rejected = ["  runs: |", "  run : |", "  RUN: |", "  # run: |", "  - run: |"]
        for value in rejected:
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.RUN_BLOCK.match(value))

    def test_an_empty_string_is_rejected(self) -> None:
        self.assertIsNone(check_action.RUN_BLOCK.match(""))

    def test_the_pattern_is_case_sensitive_and_not_multiline(self) -> None:
        self.assertEqual(check_action.RUN_BLOCK.flags & re.IGNORECASE, 0)
        self.assertEqual(check_action.RUN_BLOCK.flags & re.MULTILINE, 0)


class TestRunBlockAnchoring(unittest.TestCase):
    def test_match_is_anchored_at_the_start(self) -> None:
        self.assertIsNone(check_action.RUN_BLOCK.match("x  run: |"))
        self.assertIsNone(check_action.RUN_BLOCK.search("x  run: |"))

    def test_search_does_not_find_the_marker_after_a_prefix(self) -> None:
        self.assertIsNone(check_action.RUN_BLOCK.search("prefix  run: |"))


if __name__ == "__main__":
    unittest.main()
