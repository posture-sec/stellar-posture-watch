#!/usr/bin/env python3
"""Focused boundary tests for input_names in scripts/check_action.py (issue #197).

`input_names` walks the `inputs:` block of an action file and returns a mapping from
each input name to the list of indented lines that describe it. It is consumed today
only through `check`, so a regression in its boundary behaviour (termination,
indentation, name shape) would not be caught unless something calls it directly.

These tests call the function with strings only: no file is read and nothing touches
the network. Production code, escaping and the hidden state comment are unchanged by
this module; it adds no renderer input and writes no marker.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_action  # noqa: E402


class TestInputNamesEmpty(unittest.TestCase):
    def test_an_empty_file_has_no_inputs(self) -> None:
        self.assertEqual(check_action.input_names([]), {})

    def test_a_file_without_an_inputs_block_has_no_inputs(self) -> None:
        lines = ["name: foo", "runs:", "  using: composite"]
        self.assertEqual(check_action.input_names(lines), {})


class TestInputNamesBasic(unittest.TestCase):
    def test_a_single_input_with_no_description(self) -> None:
        lines = ["inputs:", "  gauge-ref:"]
        self.assertEqual(check_action.input_names(lines), {"gauge-ref": []})

    def test_input_descriptions_are_collected(self) -> None:
        lines = [
            "inputs:",
            "  gauge-ref:",
            "    description: Full commit sha.",
            "    required: true",
        ]
        self.assertEqual(
            check_action.input_names(lines),
            {"gauge-ref": ["description: Full commit sha.", "required: true"]},
        )

    def test_multiple_inputs_are_collected_in_order(self) -> None:
        lines = [
            "inputs:",
            "  gauge-ref:",
            "    required: true",
            "  config:",
            "    default: gauge.toml",
        ]
        self.assertEqual(
            check_action.input_names(lines),
            {
                "gauge-ref": ["required: true"],
                "config": ["default: gauge.toml"],
            },
        )

    def test_input_names_may_use_lowercase_letters_digits_and_hyphens(self) -> None:
        lines = ["inputs:", "  a:", "  a-1:", "  abc123:"]
        self.assertEqual(
            check_action.input_names(lines),
            {"a": [], "a-1": [], "abc123": []},
        )


class TestInputNamesTermination(unittest.TestCase):
    def test_the_block_ends_at_a_line_with_no_leading_spaces(self) -> None:
        lines = [
            "inputs:",
            "  gauge-ref:",
            "    required: true",
            "outputs:",
            "  exit-code:",
        ]
        self.assertEqual(check_action.input_names(lines), {"gauge-ref": ["required: true"]})

    def test_a_single_leading_space_ends_the_block(self) -> None:
        # A line that is not indented by at least two spaces terminates the block.
        lines = ["inputs:", "  gauge-ref:", " required: true"]
        self.assertEqual(check_action.input_names(lines), {"gauge-ref": []})

    def test_an_empty_line_does_not_end_the_block(self) -> None:
        lines = ["inputs:", "  gauge-ref:", "", "    required: true"]
        self.assertEqual(
            check_action.input_names(lines),
            {"gauge-ref": ["required: true"]},
        )

    def test_a_line_indented_by_three_spaces_is_not_a_description(self) -> None:
        # Descriptions need four spaces; three spaces neither names an input nor attaches.
        lines = ["inputs:", "  gauge-ref:", "   note: ignored"]
        self.assertEqual(check_action.input_names(lines), {"gauge-ref": []})


class TestInputNamesBoundaries(unittest.TestCase):
    def test_a_name_with_an_uppercase_letter_is_not_recognised(self) -> None:
        lines = ["inputs:", "  Foo:", "    required: true"]
        self.assertEqual(check_action.input_names(lines), {})

    def test_a_name_with_a_trailing_space_is_not_recognised(self) -> None:
        lines = ["inputs:", "  gauge-ref: ", "    required: true"]
        self.assertEqual(check_action.input_names(lines), {})

    def test_inputs_must_start_at_column_zero(self) -> None:
        lines = ["  inputs:", "    gauge-ref:"]
        self.assertEqual(check_action.input_names(lines), {})

    def test_a_description_before_any_input_is_ignored(self) -> None:
        lines = ["inputs:", "    stray: value", "  gauge-ref:"]
        self.assertEqual(check_action.input_names(lines), {"gauge-ref": []})


if __name__ == "__main__":
    unittest.main()
