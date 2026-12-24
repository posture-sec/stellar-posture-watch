#!/usr/bin/env python3
"""Focused boundary tests for SHA_PIN in scripts/check_action.py (issue #186).

`SHA_PIN` is the shape of a pinned `uses:` reference: an action name, `@`, exactly 40 lowercase
hex characters, and an optional ` # v...` version comment. It is consumed today only through the
workflow pin test, so a loosened pattern (a 39 or 41 character sha, an uppercase sha, a branch
name) would pass the suite unless something calls it directly.

These tests call the pattern with strings only: no file is read for the boundary cases and nothing
touches the network. Production code, escaping and the hidden state comment are unchanged by this
module; it adds no renderer input and writes no marker.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_action  # noqa: E402

SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"
PINNED = f"actions/checkout@{SHA}"


class TestShaPinAccepts(unittest.TestCase):
    def test_exactly_forty_lowercase_hex_characters_is_the_boundary(self) -> None:
        self.assertEqual(len(SHA), 40)
        self.assertIsNotNone(check_action.SHA_PIN.fullmatch(PINNED))

    def test_the_forty_character_boundary_is_exact_on_both_sides(self) -> None:
        rejected = {
            "thirty-nine": SHA[:-1],
            "forty-one": SHA + "0",
            "forty-one with a different tail": SHA + "f",
            "short sha": SHA[:7],
            "empty": "",
        }
        for label, sha in rejected.items():
            with self.subTest(label):
                self.assertIsNone(check_action.SHA_PIN.fullmatch(f"actions/checkout@{sha}"))

    def test_a_version_comment_is_optional_and_accepted(self) -> None:
        accepted = [
            PINNED,
            f"{PINNED} # v7.0.1",
            f"{PINNED} # v4",
            f"{PINNED} # v1.2.3-rc.1",
            f"{PINNED} # v7.0.1+build",
        ]
        for value in accepted:
            with self.subTest(value):
                self.assertIsNotNone(check_action.SHA_PIN.fullmatch(value))

    def test_the_name_may_use_letters_digits_dot_underscore_slash_and_hyphen(self) -> None:
        accepted = [
            f"a@{SHA}",
            f"Owner/Repo@{SHA}",
            f"owner/repo-name@{SHA}",
            f"owner/repo.name@{SHA}",
            f"owner/repo_name@{SHA}",
            f"owner/repo/path/to/action@{SHA}",
            f"owner/repo0@{SHA}",
            f"./.github/actions/local@{SHA}",
        ]
        for value in accepted:
            with self.subTest(value):
                self.assertIsNotNone(check_action.SHA_PIN.fullmatch(value))

    def test_every_uses_pin_in_the_shipped_action_matches(self) -> None:
        pins = []
        for line in (ROOT / "action.yml").read_text(encoding="utf-8").splitlines():
            found = re.match(r"^\s+uses:\s*(\S+)(\s+#.*)?$", line)
            if found and not found.group(1).startswith("./"):
                pins.append(found.group(1) + (found.group(2) or ""))
        self.assertTrue(pins, "action.yml has no third-party uses: line to check")
        for value in pins:
            with self.subTest(value):
                self.assertIsNotNone(check_action.SHA_PIN.fullmatch(value))


class TestShaPinRejects(unittest.TestCase):
    def test_a_ref_that_is_not_a_sha_is_rejected(self) -> None:
        rejected = [
            "actions/checkout@v4",
            "actions/checkout@main",
            "actions/checkout@v7.0.1",
            "actions/checkout@refs/heads/main",
            "actions/checkout",
            "actions/checkout@",
        ]
        for value in rejected:
            with self.subTest(value):
                self.assertIsNone(check_action.SHA_PIN.fullmatch(value))

    def test_hex_digits_must_be_lowercase(self) -> None:
        for value in (SHA.upper(), SHA[:20] + SHA[20:].upper(), "A" + SHA[1:]):
            with self.subTest(value):
                self.assertIsNone(check_action.SHA_PIN.fullmatch(f"actions/checkout@{value}"))

    def test_a_non_hex_character_in_the_sha_is_rejected(self) -> None:
        for bad in "gGzZ-_.@ ":
            with self.subTest(repr(bad)):
                value = SHA[:39] + bad
                self.assertIsNone(check_action.SHA_PIN.fullmatch(f"actions/checkout@{value}"))

    def test_the_name_must_be_present_and_use_only_the_allowed_characters(self) -> None:
        rejected = [
            f"@{SHA}",
            f" actions/checkout@{SHA}",
            f"actions/checkout @{SHA}",
            f"actions/check out@{SHA}",
            f"actions/checkout:v1@{SHA}",
            f"actions/checkout+x@{SHA}",
            f"actions/checkout~x@{SHA}",
            f"actions/chéckout@{SHA}",
            f"actions/checkout@@{SHA}",
            f"actions@checkout@{SHA}",
        ]
        for value in rejected:
            with self.subTest(value):
                self.assertIsNone(check_action.SHA_PIN.fullmatch(value))

    def test_the_comment_must_be_one_space_hash_one_space_v_and_a_version(self) -> None:
        rejected = [
            f"{PINNED} # v",
            f"{PINNED} # 7.0.1",
            f"{PINNED} # V7.0.1",
            f"{PINNED}  # v7.0.1",
            f"{PINNED} #v7.0.1",
            f"{PINNED}# v7.0.1",
            f"{PINNED} # v7.0.1 extra",
            f"{PINNED} # v7.0.1 ",
            f"{PINNED}\t# v7.0.1",
            f"{PINNED} #",
            f"{PINNED} # vX Y",
        ]
        for value in rejected:
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.SHA_PIN.fullmatch(value))

    def test_leading_and_trailing_whitespace_is_not_tolerated_by_fullmatch(self) -> None:
        for value in (f" {PINNED}", f"{PINNED} ", f"{PINNED}\r", f"{PINNED}\n", f"{PINNED}\n\n"):
            with self.subTest(repr(value)):
                self.assertIsNone(check_action.SHA_PIN.fullmatch(value))

    def test_a_lookalike_unicode_digit_or_letter_is_not_hex(self) -> None:
        arabic_indic_zero = "\u0660"
        fullwidth_a = "\uff41"
        for bad in (arabic_indic_zero, fullwidth_a):
            with self.subTest(hex(ord(bad))):
                value = SHA[:39] + bad
                self.assertIsNone(check_action.SHA_PIN.fullmatch(f"actions/checkout@{value}"))


class TestShaPinAnchoring(unittest.TestCase):
    """What `match` and `search` accept is part of the contract callers can lean on."""

    def test_match_is_anchored_at_the_start(self) -> None:
        self.assertIsNone(check_action.SHA_PIN.match(f"- uses: {PINNED}"))
        self.assertIsNone(check_action.SHA_PIN.search(f"- uses: {PINNED}"))

    def test_search_does_not_find_a_pin_inside_a_longer_line(self) -> None:
        self.assertIsNone(check_action.SHA_PIN.search(f"x {PINNED} y"))

    def test_dollar_lets_match_accept_one_trailing_newline_and_fullmatch_does_not(self) -> None:
        # `$` matches just before a final newline, so match() and search() accept this string
        # while fullmatch() refuses it. Callers must use fullmatch(); this pins the difference
        # so that a change to \Z, or to the callers, is a decision and not an accident.
        value = f"{PINNED}\n"
        self.assertIsNotNone(check_action.SHA_PIN.match(value))
        self.assertIsNotNone(check_action.SHA_PIN.search(value))
        self.assertIsNone(check_action.SHA_PIN.fullmatch(value))
        self.assertIsNone(check_action.SHA_PIN.match(f"{PINNED}\n\n"))

    def test_the_pattern_is_case_sensitive_and_not_multiline(self) -> None:
        self.assertEqual(check_action.SHA_PIN.flags & re.IGNORECASE, 0)
        self.assertEqual(check_action.SHA_PIN.flags & re.MULTILINE, 0)
        two_lines = f"{PINNED}\nactions/setup@{SHA}"
        self.assertIsNone(check_action.SHA_PIN.search(two_lines))


if __name__ == "__main__":
    unittest.main()
