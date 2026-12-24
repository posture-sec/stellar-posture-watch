#!/usr/bin/env python3
"""Focused boundary tests for LIST_START in scripts/check_action.py (issue #196).

`LIST_START` detects a YAML list item at the start of a line: optional leading
whitespace, a hyphen and a space. It is consumed today only through `ends_body`,
so a loosened or tightened pattern would not be caught unless something calls it
directly.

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


class TestListStartAccepts(unittest.TestCase):
    def test_a_hyphen_space_is_the_minimum_boundary(self) -> None:
        self.assertIsNotNone(check_action.LIST_START.match("- "))

    def test_leading_whitespace_is_accepted(self) -> None:
        for value in ("  - ", "\t- ", "   - item"):
            with self.subTest(repr(value)):
                self.assertIsNotNone(check_action.LIST_START.match(value))

    def test_text_after_the_space_does_not_stop_the_match(self) -> None:
        for value in ("- item", "- name: foo", "- uses: x"):
            with self.subTest(value):
                self.assertIsNotNone(check_action.LIST_START.match(value))

    def test_fullmatch_requires_the_whole_line_to_be_the_marker(self) -> None:
        self.assertIsNone(check_action.LIST_START.fullmatch("- item"))
        self.assertIsNotNone(check_action.LIST_START.fullmatch("- "))


class TestListStartRejects(unittest.TestCase):
    def test_an_empty_string_is_rejected(self) -> None:
        self.assertIsNone(check_action.LIST_START.match(""))

    def test_a_hyphen_without_a_trailing_space_is_rejected(self) -> None:
        self.assertIsNone(check_action.LIST_START.match("-"))
        self.assertIsNone(check_action.LIST_START.match("-item"))

    def test_a_hyphen_then_a_tab_is_rejected(self) -> None:
        self.assertIsNone(check_action.LIST_START.match("-\t"))

    def test_a_key_is_not_a_list_item(self) -> None:
        self.assertIsNone(check_action.LIST_START.match("a:"))
        self.assertIsNone(check_action.LIST_START.match("  a:"))

    def test_the_pattern_is_case_sensitive_and_not_multiline(self) -> None:
        self.assertEqual(check_action.LIST_START.flags & re.IGNORECASE, 0)
        self.assertEqual(check_action.LIST_START.flags & re.MULTILINE, 0)


class TestListStartAnchoring(unittest.TestCase):
    def test_match_is_anchored_at_the_start(self) -> None:
        self.assertIsNone(check_action.LIST_START.match("x - "))
        self.assertIsNone(check_action.LIST_START.search("x - "))

    def test_search_does_not_find_a_marker_inside_a_longer_line(self) -> None:
        self.assertIsNone(check_action.LIST_START.search("prefix - "))

    def test_dollar_lets_match_accept_one_trailing_newline(self) -> None:
        value = "- \n"
        self.assertIsNotNone(check_action.LIST_START.match(value))
        self.assertIsNone(check_action.LIST_START.fullmatch(value))


if __name__ == "__main__":
    unittest.main()
