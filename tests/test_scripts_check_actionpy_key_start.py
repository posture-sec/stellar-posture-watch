#!/usr/bin/env python3
"""Focused boundary tests for KEY_START in scripts/check_action.py (issue #195).

`KEY_START` detects a YAML mapping key at the start of a line: optional leading
whitespace, an identifier beginning with a letter or underscore, then letters,
digits, underscores, dots and hyphens, ending in a colon. It is consumed today only
through `ends_body`, so a loosened or tightened pattern would not be caught unless
something calls it directly.

These tests call the pattern with strings only: no file is read for the boundary
cases and nothing touches the network. Production code, escaping and the hidden
state comment are unchanged by this module; it adds no renderer input and writes
no marker.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_action  # noqa: E402


class TestKeyStartAccepts(unittest.TestCase):
    def test_a_single_letter_key_is_the_minimum_boundary(self) -> None:
        self.assertIsNotNone(check_action.KEY_START.match("a:"))

    def test_an_underscore_leads_a_key(self) -> None:
        self.assertIsNotNone(check_action.KEY_START.match("_:"))

    def test_leading_whitespace_is_accepted(self) -> None:
        for value in ("  a:", "\t a:", "   key:"):
            with self.subTest(repr(value)):
                self.assertIsNotNone(check_action.KEY_START.match(value))

    def test_keys_may_use_letters_digits_underscore_dot_and_hyphen(self) -> None:
        accepted = [
            "a:",
            "A:",
            "_a:",
            "a1:",
            "a_b:",
            "a.b:",
            "a-b:",
            "abc.def-ghi_jkl:",
            "name-with-dashes:",
        ]
        for value in accepted:
            with self.subTest(value):
                self.assertIsNotNone(check_action.KEY_START.match(value))

    def test_text_after_the_colon_does_not_stop_the_match(self) -> None:
        # match() is anchored at the start but not at the end, so a key followed by a value
        # still matches. Callers rely on that: ends_body only needs to know the line begins
        # a key.
        for value in ("a: value", "key: 1", "name: foo bar"):
            with self.subTest(value):
                self.assertIsNotNone(check_action.KEY_START.match(value))

    def test_fullmatch_requires_the_whole_line_to_be_the_key(self) -> None:
        self.assertIsNone(check_action.KEY_START.fullmatch("a: value"))
        self.assertIsNotNone(check_action.KEY_START.fullmatch("a:"))


class TestKeyStartRejects(unittest.TestCase):
    def test_an_empty_string_is_rejected(self) -> None:
        self.assertIsNone(check_action.KEY_START.match(""))

    def test_a_colon_alone_is_rejected(self) -> None:
        self.assertIsNone(check_action.KEY_START.match(":"))

    def test_leading_whitespace_then_a_colon_is_rejected(self) -> None:
        self.assertIsNone(check_action.KEY_START.match(" :"))

    def test_a_digit_cannot_lead_a_key(self) -> None:
        self.assertIsNone(check_action.KEY_START.match("1:"))
        self.assertIsNone(check_action.KEY_START.match("1a:"))

    def test_a_hyphen_cannot_lead_a_key(self) -> None:
        self.assertIsNone(check_action.KEY_START.match("-:"))
        self.assertIsNone(check_action.KEY_START.match("-a:"))

    def test_a_dot_cannot_lead_a_key(self) -> None:
        self.assertIsNone(check_action.KEY_START.match(".:"))
        self.assertIsNone(check_action.KEY_START.match(".a:"))

    def test_a_key_without_a_colon_is_rejected(self) -> None:
        self.assertIsNone(check_action.KEY_START.match("abc"))
        self.assertIsNone(check_action.KEY_START.match("abc "))

    def test_a_list_item_is_not_a_key(self) -> None:
        self.assertIsNone(check_action.KEY_START.match("- item"))
        self.assertIsNone(check_action.KEY_START.match("  - item"))

    def test_the_pattern_is_case_sensitive_and_not_multiline(self) -> None:
        self.assertEqual(check_action.KEY_START.flags & re.IGNORECASE, 0)
        self.assertEqual(check_action.KEY_START.flags & re.MULTILINE, 0)
        two_lines = "a:\nb:"
        self.assertIsNotNone(check_action.KEY_START.match(two_lines))
        self.assertIsNone(check_action.KEY_START.search("x\na:"))


class TestKeyStartAnchoring(unittest.TestCase):
    def test_match_is_anchored_at_the_start(self) -> None:
        self.assertIsNone(check_action.KEY_START.match("x a:"))
        self.assertIsNone(check_action.KEY_START.search("x a:"))

    def test_search_does_not_find_a_key_inside_a_longer_line(self) -> None:
        self.assertIsNone(check_action.KEY_START.search("prefix a:"))

    def test_dollar_lets_match_accept_one_trailing_newline(self) -> None:
        value = "a:\n"
        self.assertIsNotNone(check_action.KEY_START.match(value))
        self.assertIsNone(check_action.KEY_START.fullmatch(value))


if __name__ == "__main__":
    unittest.main()
