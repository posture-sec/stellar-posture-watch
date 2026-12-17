#!/usr/bin/env python3
"""Focused boundary tests for `locked` in scripts/lock_dev_requirements.py."""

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


class TestLockedBoundary(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = TemporaryDirectory()
        self.tmp = Path(self._directory.name)

    def tearDown(self) -> None:
        self._directory.cleanup()

    def write(self, name: str, text: str) -> Path:
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_missing_lock_file_returns_empty_list(self) -> None:
        self.assertEqual(lock_dev.locked(self.tmp / "missing.lock.txt"), [])

    def test_empty_lock_file_returns_empty_list(self) -> None:
        lock = self.write("empty.lock.txt", "")
        self.assertEqual(lock_dev.locked(lock), [])

    def test_comments_blank_lines_and_hash_lines_are_ignored(self) -> None:
        lock = self.write(
            "non_pins.lock.txt",
            "\n".join(
                [
                    "# Header comment with fake==1.0.0",
                    "   ",
                    "    --hash=sha256:abcdef0123456789 \\",
                    "    --hash=sha256:contains==equals",
                    "ruff>=0.17.6",
                ]
            )
            + "\n",
        )
        self.assertEqual(lock_dev.locked(lock), [])

    def test_normalizes_case_underscores_continuations_and_inline_comments(self) -> None:
        lock = self.write(
            "normalized.lock.txt",
            "Typing_Extensions == 4.16.0 \\  # trailing note\n",
        )
        self.assertEqual(lock_dev.locked(lock), [("typing-extensions", "4.16.0")])

    def test_representative_lock_file_returns_sorted_pairs(self) -> None:
        lock = self.write(
            "dev.lock.txt",
            "\n".join(
                [
                    "# Pinned dev tooling",
                    "ruff==0.17.6 \\",
                    "    --hash=sha256:1111 \\",
                    "    --hash=sha256:2222",
                    "",
                    "MyPy_Extensions==1.2.0 \\",
                    "    --hash=sha256:3333",
                    "mypy==2.4.0 \\",
                    "    --hash=sha256:4444",
                ]
            )
            + "\n",
        )
        self.assertEqual(
            lock_dev.locked(lock),
            [
                ("mypy", "2.4.0"),
                ("mypy-extensions", "1.2.0"),
                ("ruff", "0.17.6"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
