"""Last updated timestamps identify a real UTC minute and nonempty reason (#133)."""

import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from scripts import check_last_updated

ROOT = Path(__file__).resolve().parents[1]


class LastUpdatedFormatTest(unittest.TestCase):
    def test_bad_shapes_name_the_line_and_expected_format(self) -> None:
        for value in (
            "today",
            "2026-12-19 (reason)",
            "2026-12-19T12:00 (reason)",
            "2026-02-30T12:00Z (reason)",
            "2026-12-19T12:00Z ()",
            "2026-12-19T12:00Z (   )",
        ):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "ROADMAP.md"
                path.write_text(f"# Roadmap\nLast updated: {value}\n")
                stderr = io.StringIO()
                with redirect_stderr(stderr):
                    self.assertEqual(check_last_updated.main([str(path)]), 2)
                self.assertIn(f"{path}:2:", stderr.getvalue())
                self.assertIn("YYYY-MM-DDTHH:MMZ", stderr.getvalue())

    def test_requires_exactly_one_line(self) -> None:
        for content in (
            "# no timestamp\n",
            "Last updated: 2026-12-19T12:00Z (a)\nLast updated: 2026-12-19T12:01Z (b)\n",
        ):
            with self.subTest(content=content), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "ROADMAP.md"
                path.write_text(content)
                with redirect_stderr(io.StringIO()):
                    self.assertEqual(check_last_updated.main([str(path)]), 2)

    def test_committed_roadmap_passes(self) -> None:
        self.assertEqual(check_last_updated.main([str(ROOT / "ROADMAP.md")]), 0)
