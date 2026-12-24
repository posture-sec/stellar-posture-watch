#!/usr/bin/env python3
"""Focused boundary tests for USING_KEY in scripts/check_action.py (issue #194).

`USING_KEY` detects a `using:` key on an action step and captures its value token. It is
consumed through the composite-action check today, so a change to the indentation
requirement, the value shape or the capture group would not be caught unless something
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


class TestUsingKeyAccepts(unittest.TestCase):
    def test_a_single_indented_using_value_is_the_minimum_boundary(self) -> None:
        found = check_action.USING_KEY.match(" using: x")
        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(found.group(1), "x")

    def test_leading_whitespace_is_accepted_and_only_the_value_is_captured(self) -> None:
        for prefix in (" ", "  ", "    ", "\t", " \t "):
            value = f"{prefix}using: composite"
            with self.subTest(repr(prefix)):
                found = check_action.USING_KEY.match(value)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(1), "composite")

    def test_whitespace_between_the_colon_and_value_is_optional_or_repeated(self) -> None:
        cases = [
            ("  using:composite", "composite"),
            ("  using: composite", "composite"),
            ("  using:   composite", "composite"),
            ("  using:\tcomposite", "composite"),
            ("  using: \t composite", "composite"),
        ]
        for value, expected in cases:
            with self.subTest(repr(value)):
                found = check_action.USING_KEY.match(value)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(1), expected)

    def test_the_capture_is_the_first_non_whitespace_token(self) -> None:
        cases = [
            ("  using: composite # comment", "composite"),
            ("  using: composite extra", "composite"),
            ("  using: composite   ", "composite"),
            ("  using: docker://alpine:3", "docker://alpine:3"),
            ("  using: node20", "node20"),
        ]
        for value, expected in cases:
            with self.subTest(repr(value)):
                found = check_action.USING_KEY.match(value)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(1), expected)

    def test_fullmatch_requires_the_whole_string_to_be_key_and_token(self) -> None:
        self.assertIsNotNone(check_action.USING_KEY.fullmatch("  using: composite"))
        self.assertIsNone(check_action.USING_KEY.fullmatch("  using: composite extra"))
        self.assertIsNone(check_action.USING_KEY.fullmatch("  using: composite   "))
        self.assertIsNone(check_action.USING_KEY.fullmatch("  using: composite\n"))


class TestUsingKeyRejects(unittest.TestCase):
    def test_an_unindented_using_key_is_rejected(self) -> None:
        self.assertIsNone(check_action.USING_KEY.match("using: composite"))
        self.assertIsNone(check_action.USING_KEY.match("using:composite"))

    def test_a_using_key_with_a_blank_value_is_rejected(self) -> None:
        rejected = ["  using:", "  using:   ", "  using:\t"]
        for value in rejected:
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.USING_KEY.match(value))

    def test_other_keys_and_spellings_are_rejected(self) -> None:
        rejected = [
            "  uses: composite",
            "  using : composite",
            "  USING: composite",
            "  # using: composite",
            "  - using: composite",
            "  using composite",
        ]
        for value in rejected:
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.USING_KEY.match(value))

    def test_an_empty_string_is_rejected(self) -> None:
        self.assertIsNone(check_action.USING_KEY.match(""))

    def test_the_pattern_is_case_sensitive_and_not_multiline(self) -> None:
        self.assertEqual(check_action.USING_KEY.flags & re.IGNORECASE, 0)
        self.assertEqual(check_action.USING_KEY.flags & re.MULTILINE, 0)


class TestUsingKeyAnchoring(unittest.TestCase):
    def test_match_is_anchored_at_the_start(self) -> None:
        self.assertIsNone(check_action.USING_KEY.match("x  using: composite"))
        self.assertIsNone(check_action.USING_KEY.search("x  using: composite"))

    def test_search_does_not_find_the_marker_after_a_prefix(self) -> None:
        self.assertIsNone(check_action.USING_KEY.search("prefix  using: composite"))

    def test_match_accepts_a_trailing_newline_but_fullmatch_does_not(self) -> None:
        found = check_action.USING_KEY.match("  using: composite\n")
        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(found.group(1), "composite")
        self.assertIsNone(check_action.USING_KEY.fullmatch("  using: composite\n"))


if __name__ == "__main__":
    unittest.main()
