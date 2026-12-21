#!/usr/bin/env python3
"""Pin the watch workflow's title-keyed concurrency group and action title binding (issue #104).

The tracking issue is found by label and title, and the workflow lock must be keyed by the same
title so two policies maintained by one workflow do not serialise against each other. The title
lives in the dispatch input, so the concurrency group and every binding that identifies the issue
must use the same expression and fall back to the default on a scheduled run.

Nothing here parses YAML or touches the network: the workflow is read as text.

Run: python3 -m unittest discover -s tests -t tests
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WATCH = ROOT / ".github" / "workflows" / "watch.yml"
TITLE_DEFAULT = "Account posture watch"
TITLE_EXPR = "${{ inputs.title || 'Account posture watch' }}"
GROUP_PREFIX = "account-posture-watch-"


def dispatch_title_default(text: str) -> str | None:
    """The default of the workflow_dispatch title input, or None when it is absent."""
    in_dispatch = False
    in_inputs = False
    in_title = False
    default: str | None = None
    for line in text.splitlines():
        if line == "  workflow_dispatch:":
            in_dispatch = True
            continue
        if in_dispatch and line and not line.startswith("    "):
            break
        if not in_dispatch:
            continue
        if line == "    inputs:":
            in_inputs = True
            continue
        if in_inputs and line and not line.startswith("      "):
            break
        if not in_inputs:
            continue
        if re.fullmatch(r"      [a-z0-9_-]+:", line):
            in_title = line == "      title:"
            continue
        if in_title:
            match = re.match(r"^        default:\s*(.+?)\s*$", line)
            if match:
                default = match.group(1)
    return default


def concurrency_problems(text: str) -> list[str]:
    """Problems with the dispatch title, the concurrency group or the title bindings."""
    problems: list[str] = []
    default = dispatch_title_default(text)
    if default != TITLE_DEFAULT:
        problems.append(
            f"workflow_dispatch title input must default to {TITLE_DEFAULT!r}, got {default!r}"
        )

    lines = text.splitlines()
    starts = [index for index, line in enumerate(lines) if line == "concurrency:"]
    if len(starts) != 1:
        problems.append("watch.yml must have exactly one workflow-level concurrency block")
        return problems
    block: list[str] = []
    for line in lines[starts[0] + 1 :]:
        if line and not line.startswith(" "):
            break
        if line.strip() and not line.lstrip().startswith("#"):
            block.append(line)

    groups = [line for line in block if line.startswith("  group:")]
    expected_group = f"  group: {GROUP_PREFIX}{TITLE_EXPR}"
    if groups != [expected_group]:
        problems.append(
            f"concurrency.group must be {expected_group.strip()!r} so it ends with the title "
            f"token, got {groups!r}"
        )
    if [line for line in block if line.startswith("  cancel-in-progress:")] != [
        "  cancel-in-progress: false"
    ]:
        problems.append("concurrency.cancel-in-progress must stay false")

    title_values = [
        match.group(1).strip()
        for line in lines
        if (match := re.match(r"^\s+title:\s*(\S.*)$", line))
    ]
    if title_values != [TITLE_EXPR]:
        problems.append(
            f"the action title: must use {TITLE_EXPR!r}, got {title_values!r}"
        )
    env_titles = [
        match.group(1).strip()
        for line in lines
        if (match := re.match(r"^\s+TITLE:\s*(\S.*)$", line))
    ]
    if env_titles != [TITLE_EXPR]:
        problems.append(
            f"the write job TITLE env must use {TITLE_EXPR!r}, got {env_titles!r}"
        )
    return problems


class TestWatchConcurrencyGroup(unittest.TestCase):
    def setUp(self) -> None:
        self.text = WATCH.read_text(encoding="utf-8")

    def test_shipped_watch_declares_the_title_dispatch_input(self) -> None:
        self.assertEqual(dispatch_title_default(self.text), TITLE_DEFAULT)

    def test_group_ends_with_the_title_token_and_title_with_uses_the_same_expression(self) -> None:
        self.assertEqual(concurrency_problems(self.text), [])
        lines = self.text.splitlines()
        group = next(line for line in lines if line.startswith("  group:"))
        self.assertTrue(group.endswith(TITLE_EXPR))
        self.assertEqual(group, f"  group: {GROUP_PREFIX}{TITLE_EXPR}")
        self.assertIn("  cancel-in-progress: false", lines)
        self.assertIn(f"          title: {TITLE_EXPR}", lines)
        self.assertIn(f"          TITLE: {TITLE_EXPR}", lines)

    def test_mutations_that_diverge_are_rejected(self) -> None:
        mutations = {
            "missing title input": self.text.replace(
                "      title:\n        type: string\n", ""
            ),
            "wrong default": self.text.replace(
                "        default: Account posture watch\n",
                "        default: Other posture watch\n",
                1,
            ),
            "constant group": self.text.replace(
                f"  group: {GROUP_PREFIX}{TITLE_EXPR}",
                "  group: account-posture-watch",
            ),
            "different group expression": self.text.replace(
                f"  group: {GROUP_PREFIX}{TITLE_EXPR}",
                "  group: account-posture-watch-${{ inputs.title }}",
            ),
            "cancel in progress true": self.text.replace(
                "  cancel-in-progress: false", "  cancel-in-progress: true"
            ),
            "literal action title": self.text.replace(
                f"          title: {TITLE_EXPR}",
                "          title: Account posture watch",
            ),
            "literal write title": self.text.replace(
                f"          TITLE: {TITLE_EXPR}",
                "          TITLE: Account posture watch",
            ),
        }
        for name, mutated in mutations.items():
            with self.subTest(mutation=name):
                self.assertNotEqual(mutated, self.text)
                self.assertTrue(concurrency_problems(mutated))


if __name__ == "__main__":
    unittest.main()
