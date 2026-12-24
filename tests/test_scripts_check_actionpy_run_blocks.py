#!/usr/bin/env python3
"""Focused boundary tests for ``run_blocks`` in ``scripts/check_action.py`` (#200).

These direct text-only calls pin the boundary where a block scalar ends at the next step and
the representative one-line ``run:`` form remains a block of one shell command. They use no
fixtures, files or network access. Production code, renderer escaping and the hidden state
comment are unchanged by this module.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_action  # noqa: E402


class TestRunBlocks(unittest.TestCase):
    def test_a_next_step_boundary_ends_the_previous_block(self) -> None:
        lines = [
            "    - name: First step",
            "      run: |",
            "        echo first",
            "        echo second",
            "    - name: Next step",
            "      run: echo next",
        ]

        self.assertEqual(
            check_action.run_blocks(lines),
            [(3, lines[2:4]), (6, ["echo next"])],
        )

    def test_a_representative_inline_run_is_one_line_through_end_of_input(self) -> None:
        lines = [
            "    - name: Print status",
            '      run: printf "%s\\n" "$STATUS"',
        ]

        self.assertEqual(check_action.run_blocks(lines), [(2, ['printf "%s\\n" "$STATUS"'])])


if __name__ == "__main__":
    unittest.main()
