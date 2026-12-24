"""Duplicate task ids fail before they can inflate progress (#132)."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import roadmap_progress

ROOT = Path(__file__).resolve().parents[1]


class DuplicateTaskTest(unittest.TestCase):
    def test_duplicate_in_same_or_another_phase_names_both_lines(self) -> None:
        for next_heading in ("", "### Phase 2: Next\n"):
            with self.subTest(next_heading=next_heading):
                text = (
                    "### Phase 1: First\n- [x] **1.1** Original\n"
                    + next_heading
                    + "- [~] **1.1** Duplicate\n"
                )
                second = 4 if next_heading else 3
                with self.assertRaises(SystemExit) as raised:
                    roadmap_progress.counts(text)
                self.assertEqual(
                    str(raised.exception),
                    f"roadmap_progress: duplicate task id 1.1 on lines 2 and {second}",
                )

    def test_unique_tasks_render_and_check_silently(self) -> None:
        text = (
            "### Phase 1: First\n- [x] **1.1** Original\n"
            "- [ ] **1.2** Next\n<!-- PROGRESS:START -->\n<!-- PROGRESS:END -->\n"
        )
        rows, readiness = roadmap_progress.counts(text)
        self.assertIn("| 1 | First | 1 | 2 | 50% |", roadmap_progress.render(rows, readiness))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ROADMAP.md"
            path.write_text(
                roadmap_progress.replace_block(text, roadmap_progress.render(rows, readiness))
            )
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/roadmap_progress.py"), "--check", str(path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
