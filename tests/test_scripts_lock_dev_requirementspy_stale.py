#!/usr/bin/env python3
"""Focused boundary tests for `stale` in scripts/lock_dev_requirements.py."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "lock_dev_requirements.py"


def _load_lock_dev() -> ModuleType:
    existing = sys.modules.get("lock_dev_requirements")
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location("lock_dev_requirements", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["lock_dev_requirements"] = module
    spec.loader.exec_module(module)
    return module


lock_dev = _load_lock_dev()


class TestStaleBoundary(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = TemporaryDirectory()
        self.tmp = Path(self._directory.name)

    def tearDown(self) -> None:
        self._directory.cleanup()

    def write(self, name: str, text: str) -> Path:
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_empty_requirements_with_missing_lock_returns_no_problems(self) -> None:
        req = self.write("empty.txt", "# comments only\n\n")
        self.assertEqual(lock_dev.stale(req, self.tmp / "absent.lock.txt"), [])

    def test_empty_requirements_with_empty_lock_returns_no_problems(self) -> None:
        req = self.write("empty.txt", "")
        lock = self.write("empty.lock.txt", "")
        self.assertEqual(lock_dev.stale(req, lock), [])

    def test_fewer_hashes_than_locked_pins_reports_missing_hash(self) -> None:
        req = self.write("req.txt", "ruff==0.17.6\nmypy==2.4.0\n")
        lock = self.write(
            "lock.txt",
            "ruff==0.17.6 \\\n    --hash=sha256:aaaa\nmypy==2.4.0\n",
        )
        self.assertEqual(
            lock_dev.stale(req, lock),
            ["at least one pin carries no hash"],
        )

    def test_missing_pins_are_sorted_and_short_circuit_hash_check(self) -> None:
        req = self.write("req.txt", "Zlib_Pkg==2.0.0\nAlpha==1.0.0\nruff==0.17.6\n")
        lock = self.write("lock.txt", "ruff==0.17.6\n")
        self.assertEqual(
            lock_dev.stale(req, lock),
            [
                "alpha==1.0.0 is not in the lock",
                "zlib-pkg==2.0.0 is not in the lock",
            ],
        )

    def test_representative_current_lock_with_transitive_and_normalized_names(self) -> None:
        req = self.write("req.txt", "Ruff==0.17.6\nmypy_extensions==1.2.0\n")
        lock = self.write(
            "lock.txt",
            "\n".join(
                [
                    "mypy-extensions==1.2.0 \\",
                    "    --hash=sha256:1111",
                    "ruff==0.17.6 \\",
                    "    --hash=sha256:2222",
                    "typing-extensions==4.16.0 \\",
                    "    --hash=sha256:3333",
                ]
            )
            + "\n",
        )
        self.assertEqual(lock_dev.stale(req, lock), [])

    def test_representative_version_drift_reports_missing_declared_version(self) -> None:
        req = self.write("req.txt", "ruff==0.17.7\n")
        lock = self.write("lock.txt", "ruff==0.17.6 \\\n    --hash=sha256:1111\n")
        self.assertEqual(
            lock_dev.stale(req, lock),
            ["ruff==0.17.7 is not in the lock"],
        )


if __name__ == "__main__":
    unittest.main()
