#!/usr/bin/env python3
"""Focused boundary tests for input_refs in scripts/check_action.py (issue #198).

`input_refs` extracts every input name a line references, in dot or bracket form.
It is consumed today through the env binding collection and the run block scan, so a
missed spelling would silently leave an input unbound.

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


class TestInputRefsEmpty(unittest.TestCase):
    def test_an_empty_line_has_no_references(self) -> None:
        self.assertEqual(check_action.input_refs(""), [])

    def test_a_line_without_inputs_has_no_references(self) -> None:
        self.assertEqual(check_action.input_refs("echo hello"), [])


class TestInputRefsDotForm(unittest.TestCase):
    def test_a_dot_reference_is_extracted(self) -> None:
        self.assertEqual(check_action.input_refs("${{ inputs.config }}"), ["config"])

    def test_multiple_dot_references_are_extracted_in_order(self) -> None:
        self.assertEqual(
            check_action.input_refs("${{ inputs.a }} and ${{ inputs.b }}"),
            ["a", "b"],
        )

    def test_a_name_may_use_lowercase_letters_digits_and_hyphens(self) -> None:
        self.assertEqual(check_action.input_refs("${{ inputs.a-1 }}"), ["a-1"])


class TestInputRefsBracketForm(unittest.TestCase):
    def test_single_quoted_bracket_reference_is_extracted(self) -> None:
        self.assertEqual(check_action.input_refs("${{ inputs['config'] }}"), ["config"])

    def test_double_quoted_bracket_reference_is_extracted(self) -> None:
        self.assertEqual(check_action.input_refs('${{ inputs["config"] }}'), ["config"])

    def test_bracket_and_dot_references_are_both_extracted(self) -> None:
        self.assertEqual(
            check_action.input_refs("${{ inputs['a'] }} ${{ inputs.b }} ${{ inputs[\"c\"] }}"),
            ["a", "b", "c"],
        )


class TestInputRefsBoundaries(unittest.TestCase):
    def test_an_uppercase_name_is_not_extracted(self) -> None:
        self.assertEqual(check_action.input_refs("${{ inputs.Config }}"), [])

    def test_a_reference_with_whitespace_inside_brackets_is_extracted(self) -> None:
        self.assertEqual(check_action.input_refs("${{ inputs[ 'config' ] }}"), ["config"])

    def test_a_reference_with_no_spaces_is_extracted(self) -> None:
        self.assertEqual(check_action.input_refs("${{inputs.config}}"), ["config"])

    def test_surrounding_text_does_not_hide_a_reference(self) -> None:
        self.assertEqual(
            check_action.input_refs("TOKEN: ${{ inputs.github-token }}"),
            ["github-token"],
        )

    def test_a_malformed_bracket_reference_is_not_extracted(self) -> None:
        self.assertEqual(check_action.input_refs("${{ inputs[config] }}"), [])
        self.assertEqual(check_action.input_refs("${{ inputs['config }}"), [])


if __name__ == "__main__":
    unittest.main()
