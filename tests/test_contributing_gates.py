#!/usr/bin/env python3
"""Hold the CONTRIBUTING.md `Checks` block to every workflow script gate (issue #148).

The block under `## Checks` is the only gate list a contributor reads. CI runs additional
`scripts/` commands, so a contributor who follows the page can still fail a pull request for
a command the page never named. This test compares text only and never shells out.

1. The fenced bash block after `## Checks` is extracted, with comments and `&&` chains split
   into normalized command lines.
2. Every `run:` line in `.github/workflows/*.yml` is read, inline or block scalar, and the
   commands that invoke a path directly under `scripts/` are collected.
3. Each such command must appear in the block. Deleting either command from the block or
   adding a new `scripts/` invocation to a workflow is reported as missing.

Nothing here touches the network or edits a workflow.

Run: python3 -m unittest discover -s tests -t tests
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"

RUN_INLINE = re.compile(r"^\s+(?:-\s+)?run:\s*(\S.*)$")
RUN_BLOCK = re.compile(r"^(\s+)(?:-\s+)?run:\s*[|>][-+]?\s*$")

# A command that invokes a repository script under `scripts/`, either directly or through
# python. A relative path inside another directory (`.github/scripts/...` or a staged copy
# under `$RUNNER_TEMP/...`) does not count as a gate command.
SCRIPT_COMMAND = re.compile(r"^(?:python3?\s+)?(scripts/[^\s]+)")


def checks_block(text: str) -> str:
    """The first fenced block after the `## Checks` heading."""
    match = re.search(r"^## Checks\s*\n+```[a-z]*\n(.*?)\n```", text, re.MULTILINE | re.DOTALL)
    if match is None:
        raise AssertionError("CONTRIBUTING.md has no fenced block under `## Checks`")
    return match.group(1)


def normalize(command: str) -> str:
    command = re.sub(r"\bpython3\b", "python", command.strip())
    command = command.replace('"origin/${GITHUB_BASE_REF}"', "origin/main")
    return command.replace("origin/${GITHUB_BASE_REF}", "origin/main")


def block_commands(block: str) -> list[str]:
    """Normalized command lines from the fenced block, comments and `&&` chains split."""
    commands: list[str] = []
    for line in block.splitlines():
        stripped = line.split("#", 1)[0].strip()
        if not stripped:
            continue
        for part in stripped.split("&&"):
            part = part.strip()
            if part:
                commands.append(normalize(part))
    return commands


def run_lines(text: str) -> list[str]:
    """Every command line a workflow `run:` key carries."""
    lines = text.splitlines()
    found: list[str] = []
    index = 0
    while index < len(lines):
        block = RUN_BLOCK.match(lines[index])
        inline = RUN_INLINE.match(lines[index])
        if block:
            indent = len(block.group(1))
            index += 1
            while index < len(lines) and (
                not lines[index].strip() or len(lines[index]) - len(lines[index].lstrip()) > indent
            ):
                if lines[index].strip():
                    found.append(lines[index].strip())
                index += 1
            continue
        if inline:
            found.append(inline.group(1).strip())
        index += 1
    return found


def workflow_script_commands(text: str) -> list[str]:
    """Normalized commands in a workflow that invoke a script under `scripts/`."""
    commands: list[str] = []
    for raw in run_lines(text):
        line = raw.split("#", 1)[0].strip()
        if not line or line.endswith("\\"):
            continue
        for part in re.split(r"&&|;", line):
            part = part.strip()
            if not part:
                continue
            match = SCRIPT_COMMAND.match(part)
            if match is not None:
                commands.append(normalize(part))
    return commands


def workflow_script_commands_map(workflow_texts: dict[str, str]) -> list[str]:
    commands: list[str] = []
    for text in workflow_texts.values():
        commands.extend(workflow_script_commands(text))
    return commands


def missing_gate_commands(contributing_text: str, workflow_texts: dict[str, str]) -> list[str]:
    listed = set(block_commands(checks_block(contributing_text)))
    return sorted(set(workflow_script_commands_map(workflow_texts)) - listed)


class TestContributingGates(unittest.TestCase):
    def setUp(self) -> None:
        self.contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        self.workflows = {
            path.name: path.read_text(encoding="utf-8") for path in sorted(WORKFLOWS.glob("*.yml"))
        }

    def test_both_named_gates_are_in_the_block(self) -> None:
        commands = block_commands(checks_block(self.contributing))
        self.assertIn("python scripts/check_action.py", commands)
        self.assertIn("python scripts/sync_readme.py --check", commands)

    def test_the_block_lists_every_workflow_script_gate(self) -> None:
        self.assertEqual(missing_gate_commands(self.contributing, self.workflows), [])

    def test_deleting_either_named_command_is_reported(self) -> None:
        for line in (
            "python3 scripts/check_action.py",
            "python3 scripts/sync_readme.py --check",
        ):
            with self.subTest(line=line):
                mutated = "\n".join(
                    part for part in self.contributing.splitlines() if not part.startswith(line)
                )
                self.assertNotEqual(mutated, self.contributing)
                missing = missing_gate_commands(mutated, self.workflows)
                command = normalize(line)
                self.assertIn(command, missing)

    def test_a_new_workflow_scripts_invocation_is_reported(self) -> None:
        workflows = dict(self.workflows)
        workflows["new.yml"] = (
            "jobs:\n"
            "  check:\n"
            "    steps:\n"
            "      - name: New gate\n"
            "        run: python3 scripts/new_gate.py --check\n"
        )
        self.assertIn(
            "python scripts/new_gate.py --check",
            missing_gate_commands(self.contributing, workflows),
        )

    def test_a_non_scripts_invocation_is_ignored(self) -> None:
        workflows = {
            "scan.yml": (
                "jobs:\n"
                "  scan:\n"
                "    steps:\n"
                "      - run: python3 -I .github/scripts/malware_scan.py\n"
                '      - run: cp scripts/sync_issue.py "$RUNNER_TEMP/copy/"\n'
            )
        }
        self.assertEqual(missing_gate_commands(self.contributing, workflows), [])

    def test_comments_in_the_block_are_tolerated(self) -> None:
        text = (
            "## Checks\n\n"
            "```bash\n"
            "# a comment line\n"
            "python3 scripts/check_action.py  # reason for this gate\n"
            "scripts/check_roadmap_touched.sh origin/main\n"
            "```\n"
        )
        self.assertEqual(
            block_commands(checks_block(text)),
            ["python scripts/check_action.py", "scripts/check_roadmap_touched.sh origin/main"],
        )

    def test_block_and_inline_run_keys_are_read(self) -> None:
        text = (
            "jobs:\n"
            "  one:\n"
            "    steps:\n"
            "      - run: python3 scripts/check_action.py\n"
            "      - run: |\n"
            "          python3 scripts/new_gate.py --check\n"
        )
        self.assertEqual(
            workflow_script_commands(text),
            ["python scripts/check_action.py", "python scripts/new_gate.py --check"],
        )


if __name__ == "__main__":
    unittest.main()
