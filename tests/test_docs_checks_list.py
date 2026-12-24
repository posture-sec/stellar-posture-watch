#!/usr/bin/env python3
"""Test that the contributor `Checks` block lists every command the two gate workflows run.

Per Issue #124. A contributor who runs exactly the block in `CONTRIBUTING.md` should not meet a
red pull request for a command nobody told them about. The comparison reads text and never
shells out (`CONTRIBUTING.md`, "Tests do not touch the network", and no YAML parser: the
workflows are read the way `scripts/check_action.py` reads `action.yml`).

1. Every `run:` command in `.github/workflows/ci.yml` and `roadmap-check.yml` is extracted.
2. `python` and `python3` are one interpreter, and the base ref the roadmap gate reads from the
   runner's environment is `origin/main` for a contributor.
3. Each command, except the exclusions below, appears in the fenced block under `## Checks`.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ("ci.yml", "roadmap-check.yml")

# Commands that are CI plumbing, not a check a contributor runs by hand. Each entry is a
# normalized command prefix and says why it is not in the block.
EXCLUDED_PREFIXES = (
    # The install step: the contributor's setup, in the next paragraph, not a gate.
    "python -m pip install",
)

RUN_INLINE = re.compile(r"^\s+run:\s*(\S.*)$")
RUN_BLOCK = re.compile(r"^(\s+)run:\s*[|>][-+]?\s*$")


def run_commands(text: str) -> list[str]:
    """Each command a workflow `run:` key carries, one entry per command line."""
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


def normalize(command: str) -> str:
    command = re.sub(r"\bpython3\b", "python", command.strip())
    # The roadmap gate reads its base from the runner; a contributor's base is main.
    command = command.replace('"origin/${GITHUB_BASE_REF}"', "origin/main")
    return command.replace("origin/${GITHUB_BASE_REF}", "origin/main")


def checks_block(text: str) -> str:
    """The first fenced block after the `## Checks` heading."""
    match = re.search(r"^## Checks\s*\n+```[a-z]*\n(.*?)\n```", text, re.MULTILINE | re.DOTALL)
    if match is None:
        raise AssertionError("CONTRIBUTING.md has no fenced block under `## Checks`")
    return match.group(1)


class TestDocsChecksList(unittest.TestCase):
    def test_extractor_reads_inline_and_block_run_keys(self) -> None:
        text = (
            "    steps:\n"
            "      - name: one\n"
            "        run: python3 scripts/a.py --check\n"
            "      - name: two\n"
            "        run: |\n"
            "          ruff check .\n"
            "\n"
            "          mypy\n"
            "      - name: three\n"
            "        with:\n"
            "          x: 1\n"
        )
        self.assertEqual(
            run_commands(text), ["python3 scripts/a.py --check", "ruff check .", "mypy"]
        )

    def test_normalization_unifies_interpreter_and_base_ref(self) -> None:
        self.assertEqual(normalize("python3 -m unittest"), "python -m unittest")
        self.assertEqual(
            normalize('scripts/check_roadmap_touched.sh "origin/${GITHUB_BASE_REF}"'),
            "scripts/check_roadmap_touched.sh origin/main",
        )

    def test_every_gate_command_is_in_the_contributing_checks_block(self) -> None:
        block = normalize_block(
            checks_block((ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8"))
        )
        commands: list[str] = []
        for name in WORKFLOWS:
            text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            commands.extend(normalize(c) for c in run_commands(text))
        gates = [c for c in commands if not c.startswith(EXCLUDED_PREFIXES)]
        self.assertGreaterEqual(len(gates), 8, f"too few gate commands read: {gates}")

        missing = [c for c in gates if c not in block]
        self.assertEqual(
            missing,
            [],
            f"CONTRIBUTING.md `## Checks` block omits commands CI runs: {', '.join(missing)}",
        )


def normalize_block(block: str) -> str:
    """The block as one string of normalized lines, `&&` chains split into commands."""
    parts: list[str] = []
    for line in block.splitlines():
        for part in line.split("&&"):
            parts.append(normalize(part.split("#")[0]))
    return "\n".join(parts)


if __name__ == "__main__":
    unittest.main()
