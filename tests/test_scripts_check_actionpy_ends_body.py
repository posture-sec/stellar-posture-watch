#!/usr/bin/env python3
"""Focused boundary tests for ``ends_body`` in ``scripts/check_action.py`` (#199).

These direct text-only calls pin the YAML-node boundary at the ``run:`` key's indentation
and keep a more-indented shell line inside the body. They use no fixtures, files or network
access. Production code, renderer escaping and the hidden state comment are unchanged by
this module.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_action  # noqa: E402


class TestEndsBody(unittest.TestCase):
    def test_a_same_level_key_or_step_boundary_ends_the_body(self) -> None:
        self.assertTrue(check_action.ends_body("      shell: bash", 6))
        self.assertTrue(check_action.ends_body("    - name: Next step", 6))

    def test_a_more_indented_shell_line_is_not_a_boundary(self) -> None:
        self.assertFalse(check_action.ends_body('        echo "$STATUS"', 6))


if __name__ == "__main__":
    unittest.main()
