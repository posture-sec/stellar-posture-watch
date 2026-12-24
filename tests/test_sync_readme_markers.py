#!/usr/bin/env python3
"""A README without its metrics markers is stale, not clean (issue #151).

`sync_readme.py --check` is the guard against README drift. Before this change it rebuilt the
metrics block only when both markers were present, so a hand edit or a bad merge that deleted
`<!-- METRICS:START -->` or `<!-- METRICS:END -->` left `--check` green with the table gone.

These tests point the script at a temporary README and a temporary badge directory, so nothing
in the checkout is read or written, and stub the test count so no suite is discovered. They pin
the four cases from the issue (START missing, END missing, both missing, and the happy path),
the exact message, that a run without `--check` refuses without writing, and that the real
README and badge files are untouched by the change.
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import sync_readme  # noqa: E402

START = "<!-- METRICS:START -->"
END = "<!-- METRICS:END -->"
COUNT = 7
BADGES = ("badge-rules.json", "badge-status.json", "badge-tests.json")


class SyncReadmeMarkers(unittest.TestCase):
    def setUp(self) -> None:
        stage = tempfile.TemporaryDirectory(prefix="sync-readme-markers-")
        self.addCleanup(stage.cleanup)
        self.tmp = Path(stage.name)
        self.readme = self.tmp / "README.md"
        self.data = self.tmp / "site" / "data"
        for patcher in (
            mock.patch.object(sync_readme, "README_PATH", self.readme),
            mock.patch.object(sync_readme, "DATA_DIR", self.data),
            mock.patch.object(sync_readme, "count_tests", return_value=COUNT),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def table(self) -> str:
        return sync_readme.generate_metrics_table(COUNT, 0, 0)

    def write_readme(self, text: str) -> None:
        self.readme.write_text(text, encoding="utf-8", newline="")

    def current_readme(self) -> str:
        return f"# Title\n\nbefore\n\n{self.table()}\n\nafter\n"

    def synced(self) -> None:
        """A README and badge directory that agree with the generator."""
        self.write_readme(self.current_readme())
        self.assertTrue(sync_readme.sync())

    def snapshot(self) -> dict[str, bytes | None]:
        return {
            str(path.relative_to(self.tmp)): (path.read_bytes() if path.is_file() else None)
            for path in sorted(self.tmp.rglob("*"))
        }

    def run_sync(self, *, check: bool) -> tuple[bool, str]:
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            result = sync_readme.sync(check=check)
        return result, err.getvalue()

    def test_a_synced_readme_passes_the_check_and_says_nothing(self) -> None:
        self.synced()
        before = self.snapshot()

        result, message = self.run_sync(check=True)

        self.assertTrue(result)
        self.assertEqual(message, "")
        self.assertEqual(self.snapshot(), before)

    def test_a_missing_start_marker_is_stale_and_names_that_marker(self) -> None:
        self.synced()
        self.write_readme(self.current_readme().replace(START + "\n", ""))
        before = self.snapshot()

        result, message = self.run_sync(check=True)

        self.assertFalse(result)
        self.assertIn(START, message)
        self.assertNotIn(END, message)
        self.assertEqual(self.snapshot(), before)

    def test_a_missing_end_marker_is_stale_and_names_that_marker(self) -> None:
        self.synced()
        self.write_readme(self.current_readme().replace("\n" + END, ""))
        before = self.snapshot()

        result, message = self.run_sync(check=True)

        self.assertFalse(result)
        self.assertIn(END, message)
        self.assertNotIn(START, message)
        self.assertEqual(self.snapshot(), before)

    def test_both_markers_missing_names_both(self) -> None:
        self.synced()
        self.write_readme("# Title\n\nno metrics here\n")
        before = self.snapshot()

        result, message = self.run_sync(check=True)

        self.assertFalse(result)
        self.assertIn(START, message)
        self.assertIn(END, message)
        self.assertEqual(self.snapshot(), before)

    def test_the_message_is_one_line_in_the_script_s_own_voice(self) -> None:
        self.write_readme("no markers\n")

        _, message = self.run_sync(check=True)

        self.assertEqual(len(message.splitlines()), 1)
        self.assertTrue(message.startswith("sync_readme: "), message)
        self.assertIn("README.md", message)
        self.assertIn("nothing was written", message)

    def test_a_run_without_check_refuses_and_writes_nothing(self) -> None:
        # The choice the issue asks to be stated: a README that lost a marker is refused, not
        # repaired, because the script cannot know where the table belonged. It does not
        # create the badge directory either.
        text = "# Title\n\nno metrics here\n"
        self.write_readme(text)
        before = self.snapshot()

        result, message = self.run_sync(check=False)

        self.assertFalse(result)
        self.assertIn(START, message)
        self.assertIn(END, message)
        self.assertEqual(self.readme.read_text(encoding="utf-8"), text)
        self.assertFalse(self.data.exists())
        self.assertEqual(self.snapshot(), before)

    def test_a_run_without_check_does_not_repair_one_missing_marker(self) -> None:
        self.synced()
        broken = self.current_readme().replace(END, "")
        self.write_readme(broken)
        before = self.snapshot()

        result, message = self.run_sync(check=False)

        self.assertFalse(result)
        self.assertIn(END, message)
        self.assertEqual(self.snapshot(), before)

    def test_a_missing_marker_is_reported_even_when_the_badges_are_also_stale(self) -> None:
        self.write_readme("no markers\n")

        result, message = self.run_sync(check=True)

        self.assertFalse(result)
        self.assertIn(START, message)
        self.assertFalse(self.data.exists())

    def test_a_stale_table_with_both_markers_is_still_stale_and_is_still_rewritten(self) -> None:
        self.synced()
        stale = self.current_readme().replace(f"**{COUNT} passing**", "**1 passing**")
        self.write_readme(stale)

        result, _ = self.run_sync(check=True)
        self.assertFalse(result)
        self.assertEqual(self.readme.read_text(encoding="utf-8"), stale)

        self.assertTrue(self.run_sync(check=False)[0])
        self.assertEqual(self.readme.read_text(encoding="utf-8"), self.current_readme())

    def test_a_run_without_check_builds_the_badges_when_the_markers_are_present(self) -> None:
        self.write_readme(self.current_readme())

        self.assertTrue(self.run_sync(check=False)[0])

        self.assertEqual(sorted(p.name for p in self.data.iterdir()), list(BADGES))

    def test_a_missing_readme_file_is_not_a_marker_problem(self) -> None:
        # Out of scope for #151: the script has never required the README to exist.
        self.data.mkdir(parents=True)
        self.assertTrue(sync_readme.sync())
        self.readme.unlink(missing_ok=True)

        result, message = self.run_sync(check=True)

        self.assertTrue(result)
        self.assertEqual(message, "")

    def test_main_exits_one_on_a_missing_marker_in_both_modes(self) -> None:
        self.write_readme("no markers\n")
        for argv in (["sync_readme.py", "--check"], ["sync_readme.py"]):
            with (
                self.subTest(argv=argv),
                mock.patch.object(sys, "argv", argv),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(sync_readme.main(), 1)

    def test_the_real_readme_has_both_markers_once_and_in_order(self) -> None:
        text = (ROOT / "README.md").read_text(encoding="utf-8")

        self.assertEqual(text.count(START), 1)
        self.assertEqual(text.count(END), 1)
        self.assertLess(text.index(START), text.index(END))


if __name__ == "__main__":
    unittest.main()
