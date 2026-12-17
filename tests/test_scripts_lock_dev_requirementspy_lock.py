#!/usr/bin/env python3
"""Focused boundary tests for LOCK in scripts/lock_dev_requirements.py (issue #207)."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "lock_dev_requirements.py"

_spec = importlib.util.spec_from_file_location("lock_dev_requirements_lock_test", SCRIPT)
assert _spec and _spec.loader
lock_dev = importlib.util.module_from_spec(_spec)
sys.modules["lock_dev_requirements_lock_test"] = lock_dev
_spec.loader.exec_module(lock_dev)


class LockContract(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = TemporaryDirectory()
        self.tmp = Path(self._directory.name)

    def tearDown(self) -> None:
        self._directory.cleanup()

    def test_lock_points_to_repo_requirements_dev_lock_file(self) -> None:
        self.assertIsInstance(lock_dev.LOCK, Path)
        self.assertTrue(lock_dev.LOCK.is_absolute())
        self.assertEqual(lock_dev.LOCK, lock_dev.ROOT / "requirements-dev.lock.txt")
        self.assertEqual(lock_dev.LOCK.name, "requirements-dev.lock.txt")
        self.assertEqual(lock_dev.LOCK.parent, lock_dev.ROOT)
        self.assertNotEqual(lock_dev.LOCK, lock_dev.REQUIREMENTS)
        self.assertTrue(lock_dev.LOCK.is_file())
        self.assertEqual(lock_dev.LOCK.resolve().parent, lock_dev.ROOT.resolve())

    def test_committed_lock_has_header_and_covers_requirements(self) -> None:
        text = lock_dev.LOCK.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(lock_dev.HEADER))
        self.assertGreater(len(lock_dev.locked(lock_dev.LOCK)), 0)
        self.assertEqual(lock_dev.stale(lock_dev.REQUIREMENTS, lock_dev.LOCK), [])

    def test_main_check_fails_when_lock_is_missing_boundary(self) -> None:
        req_file = self.tmp / "requirements-dev.txt"
        req_file.write_text("ruff==0.17.6\n", encoding="utf-8")
        absent_lock = self.tmp / "requirements-dev.lock.txt"

        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            mock.patch.object(lock_dev, "REQUIREMENTS", req_file),
            mock.patch.object(lock_dev, "LOCK", absent_lock),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            code = lock_dev.main(["--check"])

        self.assertEqual(code, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("ruff==0.17.6 is not in the lock", stderr.getvalue())

    def test_main_check_passes_when_lock_covers_pin_with_hash(self) -> None:
        req_file = self.tmp / "requirements-dev.txt"
        req_file.write_text("ruff==0.17.6\n", encoding="utf-8")
        lock_file = self.tmp / "requirements-dev.lock.txt"
        lock_file.write_text(
            f"{lock_dev.HEADER}\nruff==0.17.6 \\\n    --hash=sha256:00\n",
            encoding="utf-8",
        )

        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            mock.patch.object(lock_dev, "REQUIREMENTS", req_file),
            mock.patch.object(lock_dev, "LOCK", lock_file),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            code = lock_dev.main(["--check"])

        self.assertEqual(code, 0)
        self.assertIn("covers every pin", stdout.getvalue())
        self.assertEqual(stderr.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
