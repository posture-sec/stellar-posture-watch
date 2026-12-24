#!/usr/bin/env python3
"""Focused boundary tests for SHELL_KEY in scripts/check_action.py (issue #193).

`SHELL_KEY` detects a `shell:` key on a step with at least one leading whitespace and a
non-whitespace value character after the colon. It is exercised only through the action
scan today, so a loosened or tightened pattern would not be caught unless something calls
it directly.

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


class TestShellKeyAccepts(unittest.TestCase):
    def test_a_single_indented_shell_value_is_the_minimum_boundary(self) -> None:
        self.assertIsNotNone(check_action.SHELL_KEY.match(" shell: x"))

    def test_leading_whitespace_is_accepted(self) -> None:
        accepted = [" shell: bash", "  shell: bash", "    shell: bash", "\tshell: bash"]
        for value in accepted:
            with self.subTest(repr(value)):
                self.assertIsNotNone(check_action.SHELL_KEY.match(value))

    def test_whitespace_after_the_colon_is_optional_or_repeated(self) -> None:
        accepted = [
            "  shell:bash",
            "  shell: bash",
            "  shell:   bash",
            "  shell:\tbash",
            "  shell: \t bash",
        ]
        for value in accepted:
            with self.subTest(repr(value)):
                self.assertIsNotNone(check_action.SHELL_KEY.match(value))

    def test_text_after_the_first_value_character_does_not_stop_the_match(self) -> None:
        accepted = [
            "  shell: bash -e {0}",
            "  shell: bash # comment",
            "  shell: pwsh",
            "  shell: /bin/sh",
        ]
        for value in accepted:
            with self.subTest(repr(value)):
                self.assertIsNotNone(check_action.SHELL_KEY.match(value))

    def test_any_non_whitespace_character_satisfies_the_value(self) -> None:
        for value in ("  shell: x", "  shell: # comment", "  shell: ${{ inputs.shell }}"):
            with self.subTest(repr(value)):
                self.assertIsNotNone(check_action.SHELL_KEY.match(value))

    def test_fullmatch_requires_exactly_one_value_character(self) -> None:
        self.assertIsNotNone(check_action.SHELL_KEY.fullmatch("  shell: x"))
        self.assertIsNone(check_action.SHELL_KEY.fullmatch("  shell: bash"))
        self.assertIsNone(check_action.SHELL_KEY.fullmatch("  shell: x y"))
        self.assertIsNone(check_action.SHELL_KEY.fullmatch("  shell: x\n"))


class TestShellKeyRejects(unittest.TestCase):
    def test_an_unindented_shell_key_is_rejected(self) -> None:
        self.assertIsNone(check_action.SHELL_KEY.match("shell: bash"))
        self.assertIsNone(check_action.SHELL_KEY.match("shell:bash"))

    def test_a_shell_key_with_a_blank_value_is_rejected(self) -> None:
        rejected = ["  shell:", "  shell:   ", "  shell:\t", "  shell: \n"]
        for value in rejected:
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.SHELL_KEY.match(value))

    def test_other_keys_and_spellings_are_rejected(self) -> None:
        rejected = [
            "  shells: bash",
            "  shell : bash",
            "  SHELL: bash",
            "  # shell: bash",
            "  - shell: bash",
            "  shell bash",
        ]
        for value in rejected:
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.SHELL_KEY.match(value))

    def test_an_empty_string_is_rejected(self) -> None:
        self.assertIsNone(check_action.SHELL_KEY.match(""))

    def test_the_pattern_is_case_sensitive_and_not_multiline(self) -> None:
        self.assertEqual(check_action.SHELL_KEY.flags & re.IGNORECASE, 0)
        self.assertEqual(check_action.SHELL_KEY.flags & re.MULTILINE, 0)


class TestShellKeyAnchoring(unittest.TestCase):
    def test_match_is_anchored_at_the_start(self) -> None:
        self.assertIsNone(check_action.SHELL_KEY.match("x  shell: bash"))
        self.assertIsNone(check_action.SHELL_KEY.search("x  shell: bash"))

    def test_search_does_not_find_the_marker_after_a_prefix(self) -> None:
        self.assertIsNone(check_action.SHELL_KEY.search("prefix  shell: bash"))

    def test_match_accepts_a_trailing_newline_while_fullmatch_does_not(self) -> None:
        self.assertIsNotNone(check_action.SHELL_KEY.match("  shell: x\n"))
        self.assertIsNone(check_action.SHELL_KEY.fullmatch("  shell: x\n"))


if __name__ == "__main__":
    unittest.main()
