#!/usr/bin/env python3
"""Focused boundary tests for pinned() in scripts/lock_dev_requirements.py (issue #209)."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "lock_dev_requirements.py"

_spec = importlib.util.spec_from_file_location("lock_dev_requirements_pinned_test", SCRIPT)
assert _spec and _spec.loader
lock_dev = importlib.util.module_from_spec(_spec)
sys.modules["lock_dev_requirements_pinned_test"] = lock_dev
_spec.loader.exec_module(lock_dev)


class PinnedBoundary(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = TemporaryDirectory()
        self.tmp = Path(self._directory.name)

    def tearDown(self) -> None:
        self._directory.cleanup()

    def write(self, name: str, text: str) -> Path:
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_empty_file_returns_empty_list(self) -> None:
        path = self.write("empty.txt", "")
        self.assertEqual(lock_dev.pinned(path), [])

    def test_comments_blanks_and_non_exact_lines_are_ignored(self) -> None:
        path = self.write(
            "non_exact.txt",
            (
                "# header comment\n"
                "   \n"
                "# commented-pkg==1.0.0\n"
                "ruff>=0.17.0\n"
                "mypy\n"
                "    --hash=sha256:deadbeef\n"
            ),
        )
        self.assertEqual(lock_dev.pinned(path), [])

    def test_missing_file_raises_file_not_found(self) -> None:
        with self.assertRaises(FileNotFoundError):
            lock_dev.pinned(self.tmp / "does-not-exist.txt")

    def test_pins_are_sorted_case_insensitively_preserving_name_case(self) -> None:
        path = self.write(
            "unsorted.txt",
            "Zeta==0.1.0\nalpha==2.0.0\nBeta==1.5.0\n",
        )
        self.assertEqual(
            lock_dev.pinned(path),
            [("alpha", "2.0.0"), ("Beta", "1.5.0"), ("Zeta", "0.1.0")],
        )

    def test_inline_comments_whitespace_and_hash_continuations_are_stripped(self) -> None:
        path = self.write(
            "formatted.txt",
            (
                "ruff==0.17.6 \\  # linter\n"
                "    --hash=sha256:aaa111 \\\n"
                "    --hash=sha256:bbb222\n"
                "  mypy == 2.4.0  # type checker\n"
            ),
        )
        self.assertEqual(
            lock_dev.pinned(path),
            [("mypy", "2.4.0"), ("ruff", "0.17.6")],
        )


if __name__ == "__main__":
    unittest.main()
