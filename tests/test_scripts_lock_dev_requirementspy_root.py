#!/usr/bin/env python3
"""Focused boundary tests for ROOT in scripts/lock_dev_requirements.py (issue #205)."""

from __future__ import annotations

import contextlib
import importlib.util
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "lock_dev_requirements.py"


def _load_module(module_name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(module_name, SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


lock_dev = _load_module("lock_dev_requirements_root_test")


class TestLockDevRequirementsRoot(unittest.TestCase):
    """Pin boundary and representative behaviour of lock_dev_requirements.ROOT."""

    def test_root_is_resolved_absolute_repository_directory(self) -> None:
        self.assertIsInstance(lock_dev.ROOT, Path)
        self.assertTrue(lock_dev.ROOT.is_absolute())
        self.assertEqual(lock_dev.ROOT, lock_dev.ROOT.resolve())
        self.assertTrue(lock_dev.ROOT.is_dir())
        self.assertEqual(lock_dev.ROOT, SCRIPT.resolve().parent.parent)
        self.assertEqual(lock_dev.ROOT, REPO_ROOT)
        self.assertNotEqual(lock_dev.ROOT, SCRIPT.resolve().parent)
        self.assertNotEqual(lock_dev.ROOT, lock_dev.ROOT.parent)

    def test_root_anchors_requirements_and_lock_paths(self) -> None:
        self.assertEqual(lock_dev.REQUIREMENTS, lock_dev.ROOT / "requirements-dev.txt")
        self.assertEqual(lock_dev.LOCK, lock_dev.ROOT / "requirements-dev.lock.txt")
        self.assertEqual(lock_dev.REQUIREMENTS.parent, lock_dev.ROOT)
        self.assertEqual(lock_dev.LOCK.parent, lock_dev.ROOT)

    def test_root_is_independent_of_working_directory(self) -> None:
        fresh_name = "lock_dev_requirements_root_cwd_test"
        with TemporaryDirectory() as tmpdir, contextlib.chdir(tmpdir):
            try:
                fresh = _load_module(fresh_name)
                self.assertEqual(fresh.ROOT, REPO_ROOT)
                self.assertNotEqual(fresh.ROOT, Path(tmpdir).resolve())
            finally:
                sys.modules.pop(fresh_name, None)

    def test_root_contains_representative_repository_files(self) -> None:
        for rel in (
            "action.yml",
            "ROADMAP.md",
            "requirements-dev.txt",
            "requirements-dev.lock.txt",
            "scripts/lock_dev_requirements.py",
        ):
            with self.subTest(path=rel):
                self.assertTrue((lock_dev.ROOT / rel).is_file())

    def test_representative_stale_check_via_root_paths_is_clean(self) -> None:
        problems = lock_dev.stale(
            lock_dev.ROOT / "requirements-dev.txt",
            lock_dev.ROOT / "requirements-dev.lock.txt",
        )
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
