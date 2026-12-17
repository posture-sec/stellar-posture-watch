#!/usr/bin/env python3
"""Focused boundary tests for REQUIREMENTS in scripts/lock_dev_requirements.py (issue #206)."""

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

_spec = importlib.util.spec_from_file_location("lock_dev_requirements_req_test", SCRIPT)
assert _spec and _spec.loader
lock_dev = importlib.util.module_from_spec(_spec)
sys.modules["lock_dev_requirements_req_test"] = lock_dev
_spec.loader.exec_module(lock_dev)


class RequirementsContract(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = TemporaryDirectory()
        self.tmp = Path(self._directory.name)

    def tearDown(self) -> None:
        self._directory.cleanup()

    def test_requirements_points_to_repo_requirements_dev_file(self) -> None:
        self.assertIsInstance(lock_dev.REQUIREMENTS, Path)
        self.assertTrue(lock_dev.REQUIREMENTS.is_absolute())
        self.assertEqual(lock_dev.REQUIREMENTS, lock_dev.ROOT / "requirements-dev.txt")
        self.assertEqual(lock_dev.REQUIREMENTS.name, "requirements-dev.txt")
        self.assertEqual(lock_dev.REQUIREMENTS.parent, lock_dev.ROOT)
        self.assertNotEqual(lock_dev.REQUIREMENTS, lock_dev.LOCK)
        self.assertTrue(lock_dev.REQUIREMENTS.is_file())
        self.assertEqual(lock_dev.REQUIREMENTS.resolve().parent, lock_dev.ROOT.resolve())

    def test_requirements_parses_non_empty_committed_pins(self) -> None:
        pairs = lock_dev.pinned(lock_dev.REQUIREMENTS)
        self.assertGreater(len(pairs), 0)
        for name, version in pairs:
            self.assertTrue(name)
            self.assertTrue(version)

    def test_main_check_reads_requirements_for_empty_boundary(self) -> None:
        empty_req = self.tmp / "requirements-dev.txt"
        empty_req.write_text("", encoding="utf-8")
        lock_file = self.tmp / "requirements-dev.lock.txt"
        lock_file.write_text("", encoding="utf-8")

        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            mock.patch.object(lock_dev, "REQUIREMENTS", empty_req),
            mock.patch.object(lock_dev, "LOCK", lock_file),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            code = lock_dev.main(["--check"])

        self.assertEqual(code, 0)
        self.assertIn("covers every pin", stdout.getvalue())
        self.assertEqual(stderr.getvalue(), "")

    def test_main_check_fails_when_requirements_has_unlocked_pin(self) -> None:
        req_file = self.tmp / "requirements-dev.txt"
        req_file.write_text("example-pkg==1.2.3\n", encoding="utf-8")
        lock_file = self.tmp / "requirements-dev.lock.txt"
        lock_file.write_text("", encoding="utf-8")

        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            mock.patch.object(lock_dev, "REQUIREMENTS", req_file),
            mock.patch.object(lock_dev, "LOCK", lock_file),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            code = lock_dev.main(["--check"])

        self.assertEqual(code, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("example-pkg==1.2.3 is not in the lock", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
