"""Every granted workflow permission is justified by a step that still exists (#114)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"

# (workflow, scope) -> (access, text of the step that needs it: its name, id or `uses:`).
JUSTIFICATIONS: dict[tuple[str, str], tuple[str, str]] = {
    ("ci.yml", "contents"): ("read", "uses: actions/checkout@"),
    ("gauge-matrix.yml", "contents"): ("read", "uses: actions/checkout@"),
    ("malware-scan.yml", "contents"): ("read", "uses: actions/checkout@"),
    ("pages.yml", "contents"): ("read", "uses: actions/checkout@"),
    ("pages.yml", "pages"): ("write", "uses: actions/deploy-pages@"),
    ("pages.yml", "id-token"): ("write", "uses: actions/deploy-pages@"),
    ("roadmap-check.yml", "contents"): ("read", "uses: actions/checkout@"),
    ("scorecard.yml", "contents"): ("read", "name: checkout"),
    ("scorecard.yml", "security-events"): ("write", "name: upload to code scanning"),
    ("scorecard.yml", "id-token"): ("write", "name: run analysis"),
    ("self-check.yml", "contents"): ("read", "uses: actions/checkout@"),
    ("self-check.yml", "issues"): ("read", "name: Watch the example policy"),
    ("watch.yml", "contents"): ("read", "uses: actions/checkout@"),
    ("watch.yml", "issues"): ("write", "name: Write the tracking issue"),
}
# Job grants that exceed the workflow map on purpose: SARIF upload and OIDC publishing are
# scoped to the one Scorecard job instead of the whole file.
MAY_WIDEN = {("scorecard.yml", "security-events"), ("scorecard.yml", "id-token")}
LEVEL = {"none": 0, "read": 1, "write": 2}


def grants(text: str) -> list[tuple[int, str, str]]:
    """(indent of the `permissions:` key, scope, access) for every declared scope."""
    out: list[tuple[int, str, str]] = []
    indent: int | None = None
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        depth = len(line) - len(line.lstrip())
        if stripped.startswith("permissions:"):
            if stripped != "permissions:":
                raise AssertionError(f"write permissions as a map, not {stripped!r}")
            indent = depth
        elif indent is not None and depth > indent:
            scope, _, access = stripped.partition(":")
            out.append((indent, scope, access.split("#")[0].strip()))
        else:
            indent = None
    return out


def problems(name: str, text: str) -> list[str]:
    out = []
    declared = grants(text)
    top = {scope: access for indent, scope, access in declared if indent == 0}
    on_pull_request = re.search(r"(?m)^  pull_request(_target)?:", text) is not None
    for indent, scope, access in declared:
        entry = JUSTIFICATIONS.get((name, scope))
        if entry is None or LEVEL[access] > LEVEL[entry[0]]:
            out.append(f"{name}: {scope}: {access} has no justification")
        elif entry[1] not in text:
            out.append(f"{name}: the step for {scope} ({entry[1]}) is gone")
        widens = indent and top and LEVEL[access] > LEVEL[top.get(scope, "none")]
        if widens and (name, scope) not in MAY_WIDEN:
            out.append(f"{name}: a job widens {scope} to {access}")
        if on_pull_request and access == "write":
            out.append(f"{name}: {scope}: write on a pull_request workflow")
    return out


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class TestLeastPrivilege(unittest.TestCase):
    def test_every_grant_is_justified(self) -> None:
        for workflow in sorted(WORKFLOWS.glob("*.yml")):
            with self.subTest(workflow=workflow.name):
                self.assertEqual(problems(workflow.name, read(workflow)), [])

    def test_every_table_entry_is_still_granted(self) -> None:
        declared = {
            (workflow.name, scope)
            for workflow in WORKFLOWS.glob("*.yml")
            for _, scope, _ in grants(read(workflow))
        }
        self.assertEqual(set(JUSTIFICATIONS) - declared, set())

    def test_removing_the_upload_step_leaves_an_unjustified_grant(self) -> None:
        text = read(WORKFLOWS / "scorecard.yml").split("      - name: upload to code scanning")[0]
        self.assertTrue(any("security-events" in p for p in problems("scorecard.yml", text)))

    def test_a_write_scope_on_a_pull_request_workflow_is_refused(self) -> None:
        for name in ("ci.yml", "self-check.yml", "roadmap-check.yml"):
            with self.subTest(workflow=name):
                text = read(WORKFLOWS / name).replace("contents: read", "contents: write", 1)
                self.assertNotEqual(problems(name, text), [])


if __name__ == "__main__":
    unittest.main()
