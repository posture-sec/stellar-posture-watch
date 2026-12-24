#!/usr/bin/env python3
"""Focused boundary tests for step_spans in scripts/check_action.py (issue #201).

The checker only calls this helper through its whole-file validation today, so a change to where
one step ends could make the next step's lines belong to the wrong body. These tests call the
helper directly with text only: no file is read and nothing touches the network. Production code,
escaping, and the hidden state comment are unchanged by this module.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_action  # noqa: E402


class TestStepSpans(unittest.TestCase):
    def test_a_next_step_start_ends_the_previous_span(self) -> None:
        lines = [
            "    - name: First step",
            "      id: first",
            "      run: echo first",
            "    - uses: actions/checkout@0123456789abcdef0123456789abcdef01234567",
            "      id: checkout",
            "      shell: bash",
        ]

        self.assertEqual(
            check_action.step_spans(lines),
            [(1, lines[:3]), (4, lines[3:])],
        )

    def test_a_representative_single_step_keeps_its_body_through_the_end(self) -> None:
        lines = [
            "    - uses: actions/checkout@0123456789abcdef0123456789abcdef01234567",
            "      name: Checkout",
            "      with:",
            "        fetch-depth: 0",
            "      shell: bash",
        ]

        self.assertEqual(check_action.step_spans(lines), [(1, lines)])


if __name__ == "__main__":
    unittest.main()
