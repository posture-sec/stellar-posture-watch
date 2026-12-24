#!/usr/bin/env python3
"""Focused boundary tests for step_env_names in scripts/check_action.py (issue #202).

The checker only calls this helper through its whole-file validation today, so a change to where
an ``env:`` mapping ends could let an input look bound when it is not. These tests call the helper
directly with text only: no file is read and nothing touches the network. Production code,
escaping, and the hidden state comment are unchanged by this module.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_action  # noqa: E402


class TestStepEnvNames(unittest.TestCase):
    def test_a_non_env_line_ends_the_mapping_at_the_boundary(self) -> None:
        lines = [
            "      env:",
            "        CONFIG: ${{ inputs.config }}",
            "      run: |",
            "        echo ${{ inputs.unbound }}",
            "        LATER: ${{ inputs.later }}",
        ]

        self.assertEqual(check_action.step_env_names(lines), {"config"})

    def test_multiple_env_mappings_collect_representative_input_references(self) -> None:
        lines = [
            "      env:",
            "        CONFIG: ${{ inputs.config }}",
            "        GAUGE_REF: ${{ inputs['gauge-ref'] }}",
            "      name: Next step",
            "      env:",
            "        TOKEN: ${{ inputs.github-token }}",
        ]

        self.assertEqual(
            check_action.step_env_names(lines),
            {"config", "gauge-ref", "github-token"},
        )


if __name__ == "__main__":
    unittest.main()
