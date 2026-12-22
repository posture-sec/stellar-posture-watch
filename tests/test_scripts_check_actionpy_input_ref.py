#!/usr/bin/env python3
"""Focused boundary tests for INPUT_REF in scripts/check_action.py (issue #187).

`INPUT_REF` is the shape of an input reference inside an expression: the `${{ ... }}` wrapper,
the `inputs` context, and the name in dotted form (`inputs.title`) or quoted bracket form
(`inputs['title']`, `inputs["title"]`). Both capture groups are load-bearing: `input_refs`
collects `group(1) or group(2)` for every match, so a pattern that stops seeing bracket form,
or that starts seeing an unquoted bracket, changes which inputs count as bound.

These tests call the pattern with strings only. No file is read for the boundary cases and
nothing touches the network. Production code is unchanged by this module, so the renderer's
escaping and the hidden state comment are unchanged with it: this module adds no renderer
input and writes no marker.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_action  # noqa: E402


class TestInputRefAccepts(unittest.TestCase):
    def test_the_smallest_dotted_reference_is_the_boundary(self) -> None:
        found = check_action.INPUT_REF.fullmatch("${{inputs.a}}")
        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(found.group(1), "a")
        self.assertIsNone(found.group(2))

    def test_whitespace_inside_the_expression_is_optional_or_repeated(self) -> None:
        accepted = [
            "${{inputs.a}}",
            "${{ inputs.a }}",
            "${{  inputs.a  }}",
            "${{ inputs.a\t}}",
        ]
        for value in accepted:
            with self.subTest(repr(value)):
                found = check_action.INPUT_REF.fullmatch(value)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(1), "a")

    def test_both_quote_styles_capture_the_bracket_form(self) -> None:
        accepted = {"${{ inputs['a-b'] }}": "a-b", '${{ inputs["a-b"] }}': "a-b"}
        for value, name in accepted.items():
            with self.subTest(value):
                found = check_action.INPUT_REF.fullmatch(value)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(2), name)
                self.assertIsNone(found.group(1))

    def test_whitespace_between_the_brackets_and_the_quotes_is_optional(self) -> None:
        # `inputs[` is one token: there is no room for whitespace between the context and the
        # selector, only inside the brackets. The refused spelling is pinned in the rejects.
        accepted = ["${{ inputs[ 'a' ] }}", "${{ inputs[\t'a'\t] }}"]
        for value in accepted:
            with self.subTest(repr(value)):
                found = check_action.INPUT_REF.fullmatch(value)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(2), "a")

    def test_the_name_character_class_is_lowercase_letters_digits_and_hyphens(self) -> None:
        for name in ("a", "0", "-", "-a", "a-b", "gauge-ref", "9-1-1"):
            with self.subTest(name):
                found = check_action.INPUT_REF.fullmatch(f"${{{{ inputs.{name} }}}}")
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(1), name)

    def test_the_expression_wrapper_itself_is_whitespace_tolerant(self) -> None:
        # `\s` includes newlines, so the wrapper accepts a reference broken across lines. YAML
        # would refuse that expression; this pins the character class rather than the file
        # syntax, so a future tightening is a decision and not an accident.
        for value in ("${{\ninputs.a\n}}", "${{ inputs.a\n}}"):
            with self.subTest(repr(value)):
                self.assertIsNotNone(check_action.INPUT_REF.fullmatch(value))

    def test_the_two_quote_styles_are_not_paired(self) -> None:
        # Each delimiter is its own character class, so a mixed pair matches: the pattern is a
        # reference finder, not a YAML parser, and the runner is what refuses the expression.
        for opener, closer in (("'", '"'), ('"', "'")):
            value = f"${{{{ inputs[{opener}a{closer}] }}}}"
            with self.subTest(value):
                found = check_action.INPUT_REF.fullmatch(value)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(2), "a")

    def test_both_groups_are_returned_per_match_in_findall_order(self) -> None:
        # `input_refs` runs `findall` and keeps the non-empty group, so the tuple shape and the
        # order are part of the contract this test pins.
        line = "x ${{ inputs.first }} ${{ inputs['second'] }} ${{ inputs.third }}"
        self.assertEqual(
            check_action.INPUT_REF.findall(line),
            [("first", ""), ("", "second"), ("third", "")],
        )
        self.assertEqual(check_action.input_refs(line), ["first", "second", "third"])

    def test_search_finds_a_reference_after_a_prefix(self) -> None:
        # `match` is anchored at the start of the string, `search` is not, and the production
        # reader calls `findall`: a reference after `title:` has to be found too.
        line = "        title: ${{ inputs.title }}"
        self.assertIsNone(check_action.INPUT_REF.match(line))
        self.assertIsNotNone(check_action.INPUT_REF.search(line))

    def test_every_input_reference_in_the_shipped_action_is_found(self) -> None:
        refs = [
            name
            for line in (ROOT / "action.yml").read_text(encoding="utf-8").splitlines()
            for name in check_action.input_refs(line)
        ]
        self.assertTrue(refs, "action.yml has no input reference to check")
        for name in refs:
            with self.subTest(name):
                self.assertRegex(name, r"^[a-z0-9-]+$")


class TestInputRefRejects(unittest.TestCase):
    def test_a_reference_without_a_name_is_rejected(self) -> None:
        for value in ("${{ inputs }}", "${{ inputs. }}", "${{ inputs[] }}", "${{ inputs[''] }}"):
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.INPUT_REF.match(value))

    def test_the_name_must_be_lowercase_letters_digits_or_hyphens(self) -> None:
        for name in ("A", "a_b", "a.b", "café", "a b", "a/b", "a@b"):
            with self.subTest(name):
                self.assertIsNone(check_action.INPUT_REF.match(f"${{{{ inputs.{name} }}}}"))
                self.assertIsNone(check_action.INPUT_REF.match(f"${{{{ inputs['{name}'] }}}}"))

    def test_an_unquoted_bracket_reference_is_rejected(self) -> None:
        # The runner accepts it; this pattern does not, and `check()` reports the input as never
        # bound. Pinning that keeps the refusal visible instead of silent.
        rejected = [
            "${{ inputs[a] }}",
            "${{ inputs[a b] }}",
            "${{ inputs[] }}",
        ]
        for value in rejected:
            with self.subTest(value):
                self.assertIsNone(check_action.INPUT_REF.fullmatch(value))

    def test_a_different_context_or_a_spaced_selector_is_rejected(self) -> None:
        rejected = [
            "${{ env.a }}",
            "${{ steps.a.outputs.b }}",
            "${{ inputs . a }}",
            "${{ inputs. a }}",
            "${{ inputs[ 'a' ] .x }}",
            "${ { inputs.a }}",
            "$ { inputs.a }",
            "${{ inputs.a }",
        ]
        for value in rejected:
            with self.subTest(value):
                self.assertIsNone(check_action.INPUT_REF.match(value))

    def test_a_space_before_the_selector_is_rejected(self) -> None:
        # The dotted form tolerates whitespace around the dot (`inputs . a` is refused too, but
        # `inputs.a` and `inputs['a']` are the only selectors the pattern reads after the name).
        for value in ("${{ inputs ['a'] }}", "${{ inputs\t['a'] }}", "${{ inputs . a }}"):
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.INPUT_REF.fullmatch(value))

    def test_the_pattern_is_case_sensitive_and_not_multiline(self) -> None:
        self.assertEqual(check_action.INPUT_REF.flags & re.IGNORECASE, 0)
        self.assertEqual(check_action.INPUT_REF.flags & re.MULTILINE, 0)
        self.assertIsNone(check_action.INPUT_REF.search("${{ INPUTS.a }}"))

    def test_a_reference_with_trailing_text_is_not_a_full_match(self) -> None:
        self.assertIsNotNone(check_action.INPUT_REF.match("${{ inputs.a }} more"))
        self.assertIsNone(check_action.INPUT_REF.fullmatch("${{ inputs.a }} more"))


if __name__ == "__main__":
    unittest.main()
