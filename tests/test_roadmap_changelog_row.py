#!/usr/bin/env python3
"""Hold the roadmap gate to requiring a changelog row when a task checkbox moves (issue #139).

`scripts/check_roadmap_touched.sh` already refuses a pull request that edits files without
editing `ROADMAP.md`, and one that edits `ROADMAP.md` without bumping `Last updated`. This
module covers the third case: a task checkbox moved but section 8 gained no dated row.

A scratch git repository is built per case, the script is run against its `main`, and the
exit status and message are asserted:

1. A task line changed with no added `| YYYY-MM-DD |` row fails with the sentence.
2. The same change with a changelog row passes.
3. A documentation-only bump with no task change passes.
4. `- [ ]`, `- [x]` and `- [~]` on the diff's added or removed lines all count as task changes.

Nothing here touches the network or the real repository.
"""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TOUCHED = REPO / "scripts" / "check_roadmap_touched.sh"
IDENTITY = ["-c", "user.name=Scratch", "-c", "user.email=scratch@example.invalid"]
MESSAGE = "ROADMAP.md changes a task checkbox but adds no changelog row"


def roadmap_text() -> str:
    return "\n".join(
        [
            "# ROADMAP: scratch",
            "",
            "Last updated: 2026-11-02T00:00Z (seed)",
            "",
            "### Phase 0: Ground work",
            "",
            "- [ ] **0.1** First task.",
            "- [ ] **0.2** Second task.",
            "",
            "## 8. Changelog",
            "",
            "| Date (UTC) | Change | Tasks |",
            "| --- | --- | --- |",
            "",
        ]
    )


def git_env(home: Path) -> dict[str, str]:
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"GITHUB_BASE_REF", "GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE"}
    }
    (home / "gitconfig").touch()
    env.update(
        HOME=str(home),
        GIT_CONFIG_GLOBAL=str(home / "gitconfig"),
        GIT_CONFIG_SYSTEM=os.devnull,
        GIT_TERMINAL_PROMPT="0",
    )
    return env


class Scratch(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="roadmap-changelog-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        home = self.root / "home"
        home.mkdir()
        self.env = git_env(home)
        self.path = self.root / "ROADMAP.md"
        self.path.write_text(roadmap_text(), encoding="utf-8")
        self.git("init", "-q", "-b", "main", ".")
        self.git("add", "ROADMAP.md")
        self.git(*IDENTITY, "commit", "-q", "-m", "seed main")
        self.git("checkout", "-q", "-b", "feat/change")

    def git(self, *args: str) -> str:
        done = subprocess.run(
            ["git", *args],
            capture_output=True,
            text=True,
            cwd=self.root,
            env=self.env,
            check=True,
        )
        return done.stdout

    def run_touched(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(TOUCHED), "main"],
            capture_output=True,
            text=True,
            cwd=self.root,
            env=self.env,
        )

    def commit_roadmap(self, text: str, message: str = "docs: roadmap change") -> None:
        self.path.write_text(text, encoding="utf-8")
        self.git("add", "ROADMAP.md")
        self.git(*IDENTITY, "commit", "-q", "-m", message)

    @staticmethod
    def bump_date(text: str) -> str:
        return re.sub(
            r"^Last updated: .*$",
            "Last updated: 2026-11-03T00:00Z (task moved)",
            text,
            count=1,
            flags=re.MULTILINE,
        )


class TestChangelogRowGate(Scratch):
    def test_a_task_change_without_a_row_is_refused(self) -> None:
        text = self.bump_date(
            self.path.read_text(encoding="utf-8").replace(
                "- [ ] **0.2** Second task.", "- [x] **0.2** Second task."
            )
        )
        self.commit_roadmap(text)
        done = self.run_touched()
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn(MESSAGE, done.stderr)
        self.assertNotIn("Traceback", done.stderr)

    def test_a_task_change_with_a_row_passes(self) -> None:
        text = self.bump_date(
            self.path.read_text(encoding="utf-8").replace(
                "- [ ] **0.2** Second task.", "- [x] **0.2** Second task."
            )
        )
        text += "| 2026-11-03 | Tick 0.2 | 0.2 |\n"
        self.commit_roadmap(text)
        done = self.run_touched()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("2026-11-03T00:00Z", done.stdout)

    def test_a_documentation_only_bump_passes_without_a_row(self) -> None:
        text = self.path.read_text(encoding="utf-8").replace(
            "Phase 0: Ground work", "Phase 0: Ground work and notes"
        )
        text = self.bump_date(text)
        self.commit_roadmap(text)
        done = self.run_touched()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("2026-11-03T00:00Z", done.stdout)

    def test_all_three_checkbox_marks_count_on_changed_lines(self) -> None:
        names = {" ": "space", "x": "done", "~": "wip"}
        for mark in (" ", "x", "~"):
            with self.subTest(mark=mark):
                self.git("checkout", "-q", "-B", f"feat/mark-{names[mark]}", "main")
                text = self.bump_date(
                    self.path.read_text(encoding="utf-8").replace(
                        "- [ ] **0.2** Second task.", f"- [{mark}] **0.2** Second task, reworded."
                    )
                )
                self.commit_roadmap(text)
                done = self.run_touched()
                self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
                self.assertIn(MESSAGE, done.stderr)

    def test_a_changelog_row_with_a_timestamp_still_counts(self) -> None:
        text = self.bump_date(
            self.path.read_text(encoding="utf-8").replace(
                "- [ ] **0.1** First task.", "- [~] **0.1** First task."
            )
        )
        text += "| 2026-11-03T12:34Z | Partial 0.1 | 0.1 |\n"
        self.commit_roadmap(text)
        done = self.run_touched()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
