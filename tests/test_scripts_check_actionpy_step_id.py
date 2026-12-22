#!/usr/bin/env python3
"""Focused boundary tests for STEP_ID in scripts/check_action.py (issue #188).

`STEP_ID` reads a step's `id:` key and captures its name. `check()` groups the matches by name
and refuses two steps that share one, because the runner resolves `steps.<id>.outputs` to one of
them with no visible rule; the output scan then refuses a `value:` that names an id no step
carries. A pattern that starts accepting five spaces would read a `with:` key as a step id, and
one that stops accepting six would drop real ids from the duplicate map.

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


class TestStepIdAccepts(unittest.TestCase):
    def test_six_spaces_before_the_key_is_the_boundary(self) -> None:
        found = check_action.STEP_ID.fullmatch("      id: build-2")
        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(found.group(1), "build-2")

    def test_the_indent_boundary_is_exact_on_both_sides(self) -> None:
        rejected = {
            "no indent": "id: build",
            "one space": " id: build",
            "five spaces": "     id: build",
            "seven spaces": "       id: build",
            "eight spaces": "        id: build",
        }
        for label, value in rejected.items():
            with self.subTest(label):
                self.assertIsNone(check_action.STEP_ID.fullmatch(value))

    def test_the_indent_may_be_any_six_whitespace_characters(self) -> None:
        # `\s{6}` is six whitespace characters, not six spaces: a tab-indented file counts.
        for prefix in ("      ", "\t\t\t\t\t\t", " \t \t \t"):
            with self.subTest(repr(prefix)):
                found = check_action.STEP_ID.fullmatch(f"{prefix}id: build")
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(1), "build")

    def test_whitespace_between_the_colon_and_the_name_is_optional_or_repeated(self) -> None:
        for value in ("      id:build", "      id: build", "      id:   build"):
            with self.subTest(value):
                found = check_action.STEP_ID.fullmatch(value)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(1), "build")

    def test_trailing_whitespace_after_the_name_is_allowed(self) -> None:
        for value in ("      id: build", "      id: build ", "      id: build\t"):
            with self.subTest(repr(value)):
                found = check_action.STEP_ID.fullmatch(value)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(1), "build")

    def test_the_name_character_class_is_lowercase_letters_digits_and_hyphens(self) -> None:
        for name in ("a", "0", "-", "-a", "a-b-0", "scan", "9"):
            with self.subTest(name):
                found = check_action.STEP_ID.fullmatch(f"      id: {name}")
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.group(1), name)

    def test_the_whitespace_class_lets_a_newline_supply_the_indent(self) -> None:
        # A blank-line prefix satisfies `\s{6}`. `check()` reads one line at a time, so this
        # string never reaches the pattern from a file; the test pins the class, not the caller.
        self.assertIsNotNone(check_action.STEP_ID.fullmatch("\n\n\n\n\n\nid: build"))

    def test_the_shipped_action_step_ids_all_match(self) -> None:
        ids = [
            match.group(1)
            for line in (ROOT / "action.yml").read_text(encoding="utf-8").splitlines()
            if (match := check_action.STEP_ID.match(line))
        ]
        self.assertEqual(ids, ["gauge", "find", "render", "write"])


class TestStepIdRejects(unittest.TestCase):
    def test_an_empty_name_is_rejected(self) -> None:
        for value in ("      id:", "      id: ", "      id:   \t"):
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.STEP_ID.fullmatch(value))

    def test_the_name_must_be_lowercase_letters_digits_or_hyphens(self) -> None:
        for name in ("Build", "BUILD", "build_2", "build.2", "café", "build 2", "build/x"):
            with self.subTest(name):
                self.assertIsNone(check_action.STEP_ID.fullmatch(f"      id: {name}"))

    def test_a_trailing_comment_is_rejected(self) -> None:
        # `\s*$` allows only whitespace after the name, so a comment turns the line into a
        # non-match and the id disappears from the duplicate map. Pinning it makes that visible.
        self.assertIsNone(check_action.STEP_ID.fullmatch("      id: build # comment"))
        self.assertIsNone(check_action.STEP_ID.match("      id: build # comment"))

    def test_lookalike_keys_and_other_casing_are_rejected(self) -> None:
        rejected = [
            "      ids: build",
            "      ID: build",
            "      Id: build",
            "      id : build",
            "      id:build:",
            "      - id: build",
            "    with:",
            "      with:",
        ]
        for value in rejected:
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.STEP_ID.match(value))

    def test_the_pattern_is_case_sensitive_and_not_multiline(self) -> None:
        self.assertEqual(check_action.STEP_ID.flags & re.IGNORECASE, 0)
        self.assertEqual(check_action.STEP_ID.flags & re.MULTILINE, 0)
        self.assertIsNone(check_action.STEP_ID.search("steps:\n      id: build"))


class TestStepIdAnchoring(unittest.TestCase):
    def test_match_is_anchored_at_the_start(self) -> None:
        self.assertIsNone(check_action.STEP_ID.match("x      id: build"))
        self.assertIsNone(check_action.STEP_ID.search("x      id: build"))

    def test_trailing_whitespace_runs_are_absorbed_but_trailing_text_is_not(self) -> None:
        # `\s*$` absorbs any run of trailing whitespace, newlines included, so a value with one
        # or several trailing newlines is a full match. What it refuses is any trailing text,
        # because `$` then has no position left to match. Callers use match() on one line at a
        # time, and this pins both sides so a change to the trailing class is a decision.
        for value in ("      id: build\n", "      id: build\n\n\n"):
            with self.subTest(repr(value)):
                self.assertIsNotNone(check_action.STEP_ID.fullmatch(value))
                self.assertIsNotNone(check_action.STEP_ID.match(value))
        self.assertIsNone(check_action.STEP_ID.match("      id: build\nnext: x"))
        self.assertIsNone(check_action.STEP_ID.fullmatch("      id: build\nnext: x"))


if __name__ == "__main__":
    unittest.main()
