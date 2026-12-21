#!/usr/bin/env python3
"""Pin-check every third-party `uses:` outside `action.yml` (issue #110).

`scripts/check_action.py` checks the pins in `action.yml`; this guard extends the same rule to
every workflow under `.github/workflows` and to the shipped `example/workflow.yml`. Each
reference is recorded with its path and line, local actions, `docker://` images and the example's
explicit placeholder stay exempt, and a short sha or a missing release comment fails with
`path:line`. Mutation cases prove both failures fire.

Nothing here changes a workflow pin or touches the network.

Run: python3 -m unittest discover -s tests -t tests
"""

from __future__ import annotations

import re
import unittest
from dataclasses import dataclass
from pathlib import Path

from test_workflows_pins import uses_lines

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
EXAMPLE = ROOT / "example" / "workflow.yml"
PLACEHOLDER = "posture-sec/stellar-posture-watch@REPLACE-WITH-A-SHA-YOU-READ"
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")


@dataclass(frozen=True)
class Reference:
    path: str
    line: int
    target: str


def shipped_files() -> list[Path]:
    return [*sorted(WORKFLOWS.rglob("*.yml")), EXAMPLE]


def is_exempt(target: str) -> bool:
    local = target.startswith("./") and not any(char.isspace() for char in target)
    return local or target.startswith("docker://") or target == PLACEHOLDER


def split_value(value: str) -> tuple[str, str, str]:
    target, separator, comment = value.partition(" # ")
    if len(target) >= 2 and target[0] in "\"'" and target[-1] == target[0]:
        target = target[1:-1]
    return target, separator, comment


def scan_text(
    text: str, path: str
) -> tuple[list[Reference], list[Reference], list[str]]:
    references: list[Reference] = []
    exemptions: list[Reference] = []
    problems: list[str] = []
    for line_number, value in uses_lines(text):
        target, separator, comment = split_value(value)
        record = Reference(path=path, line=line_number, target=target)
        references.append(record)
        if is_exempt(target):
            exemptions.append(record)
            continue
        name, at, sha = target.partition("@")
        if not at or not name or not FULL_SHA.fullmatch(sha):
            problems.append(
                f"{path}:{line_number}: {target} must be pinned by a full 40-character "
                "commit sha"
            )
            continue
        if not separator or not comment.strip():
            problems.append(
                f"{path}:{line_number}: {target} is pinned without a # release comment"
            )
    return references, exemptions, problems


def scan_files(
    files: list[Path],
) -> tuple[list[Reference], list[Reference], list[str]]:
    references: list[Reference] = []
    exemptions: list[Reference] = []
    problems: list[str] = []
    for path in files:
        relative = path.relative_to(ROOT).as_posix()
        found_refs, found_exempt, found_problems = scan_text(
            path.read_text(encoding="utf-8"), relative
        )
        references.extend(found_refs)
        exemptions.extend(found_exempt)
        problems.extend(found_problems)
    return references, exemptions, problems


class TestWorkflowPins(unittest.TestCase):
    def test_inventory_walks_every_workflow_and_the_example(self) -> None:
        files = shipped_files()
        self.assertIn(EXAMPLE, files)
        self.assertEqual(
            [path for path in files if path != EXAMPLE],
            sorted(WORKFLOWS.rglob("*.yml")),
        )
        references, _, problems = scan_files(files)
        self.assertEqual(problems, [])
        self.assertTrue(references, "no uses: references found")
        self.assertEqual(
            {reference.path for reference in references},
            {path.relative_to(ROOT).as_posix() for path in files},
        )
        for reference in references:
            with self.subTest(path=reference.path, line=reference.line):
                lines = (ROOT / reference.path).read_text(encoding="utf-8").splitlines()
                self.assertGreaterEqual(reference.line, 1)
                self.assertIn("uses:", lines[reference.line - 1])

    def test_exemption_list_is_the_two_local_forms_and_the_placeholder(self) -> None:
        _, exemptions, _ = scan_files(shipped_files())
        self.assertEqual(
            [(reference.path, reference.target) for reference in exemptions],
            [
                (".github/workflows/self-check.yml", "./"),
                (".github/workflows/self-check.yml", "./"),
                (".github/workflows/watch.yml", "./"),
                ("example/workflow.yml", PLACEHOLDER),
            ],
        )

    def test_local_docker_and_placeholder_forms_are_exempt(self) -> None:
        text = (
            "steps:\n"
            "  - uses: ./\n"
            "  - uses: docker://alpine:3.20\n"
            f"  - uses: {PLACEHOLDER}\n"
        )
        references, exemptions, problems = scan_text(text, "fixture.yml")
        self.assertEqual(problems, [])
        self.assertEqual(len(references), 3)
        self.assertEqual(
            [(reference.line, reference.target) for reference in exemptions],
            [(2, "./"), (3, "docker://alpine:3.20"), (4, PLACEHOLDER)],
        )

    def test_short_sha_mutation_fails_with_path_and_line(self) -> None:
        text = "steps:\n  - uses: actions/checkout@3d3c42e # v7.0.1\n"
        _, exemptions, problems = scan_text(text, "fixture.yml")
        self.assertEqual(exemptions, [])
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("fixture.yml:2:", problems[0])
        self.assertIn("full 40-character commit sha", problems[0])

    def test_missing_release_comment_mutation_fails_with_path_and_line(self) -> None:
        sha = "a" * 40
        text = f"steps:\n  - uses: owner/repo@{sha}\n"
        _, exemptions, problems = scan_text(text, "fixture.yml")
        self.assertEqual(exemptions, [])
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("fixture.yml:2:", problems[0])
        self.assertIn("without a # release comment", problems[0])

    def test_full_sha_with_release_comment_passes(self) -> None:
        sha = "b" * 40
        text = f"steps:\n  - uses: owner/repo/sub@{sha} # v1.2.3\n"
        references, exemptions, problems = scan_text(text, "fixture.yml")
        self.assertEqual(problems, [])
        self.assertEqual(exemptions, [])
        self.assertEqual(
            references, [Reference(path="fixture.yml", line=2, target=f"owner/repo/sub@{sha}")]
        )


if __name__ == "__main__":
    unittest.main()
