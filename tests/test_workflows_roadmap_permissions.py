"""`roadmap-check.yml` stays at exactly `contents: read` (#116)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "roadmap-check.yml"
FORBIDDEN = re.compile(r"^\s*(contents|issues|id-token):\s*write\b")


def block(text: str, key: str) -> list[str]:
    """The indented, non-comment lines under a top-level `key:`."""
    found = re.search(rf"(?m)^{key}:\n((?:[ \t]+.*\n|\n)*)", text)
    return [
        line.strip()
        for line in (found.group(1) if found else "").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def problems(text: str) -> list[str]:
    out = [
        f"line {number}: {line.strip()}"
        for number, line in enumerate(text.splitlines(), 1)
        if FORBIDDEN.match(line)
    ]
    if block(text, "permissions") != ["contents: read"]:
        out.append(f"workflow permissions are {block(text, 'permissions')}")
    if re.search(r"(?m)^[ \t]+permissions:", text):
        out.append("a job declares its own permissions")
    if block(text, "on") != ["pull_request:"]:
        out.append(f"triggers are {block(text, 'on')}")
    return out


class TestRoadmapCheckPermissions(unittest.TestCase):
    def test_the_gate_holds_one_read_permission(self) -> None:
        self.assertEqual(problems(WORKFLOW.read_text(encoding="utf-8")), [])

    def test_widened_copies_are_refused(self) -> None:
        text = WORKFLOW.read_text(encoding="utf-8")
        for old, new in (
            ("  contents: read\n", "  contents: read\n  id-token: write\n"),
            ("  contents: read\n", "  contents: write\n"),
            (
                "    runs-on: ubuntu-latest\n",
                "    runs-on: ubuntu-latest\n    permissions:\n      issues: write\n",
            ),
            ("  pull_request:\n", "  pull_request:\n  push:\n"),
        ):
            with self.subTest(new=new):
                self.assertNotEqual(problems(text.replace(old, new, 1)), [])


if __name__ == "__main__":
    unittest.main()
