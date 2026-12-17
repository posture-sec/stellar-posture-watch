#!/usr/bin/env python3
"""Focused boundary tests for `resolve` in scripts/lock_dev_requirements.py."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest.mock import patch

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


class TestResolveBoundary(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = TemporaryDirectory()
        self.tmp = Path(self._directory.name)
        self.req = self.tmp / "requirements-dev.txt"
        self.req.write_text("ruff==0.17.6\n", encoding="utf-8")

    def tearDown(self) -> None:
        self._directory.cleanup()

    def test_empty_install_list_returns_empty_closure(self) -> None:
        fake = subprocess.CompletedProcess(
            args=["pip"],
            returncode=0,
            stdout=json.dumps({"install": []}),
            stderr="",
        )
        with patch.object(lock_dev.subprocess, "run", return_value=fake):
            self.assertEqual(lock_dev.resolve(self.req), [])

    def test_nonzero_pip_exit_raises_system_exit_with_path_and_stderr(self) -> None:
        fake = subprocess.CompletedProcess(
            args=["pip"],
            returncode=1,
            stdout="",
            stderr="ERROR: Could not find a version that satisfies the requirement",
        )
        with (
            patch.object(lock_dev.subprocess, "run", return_value=fake),
            self.assertRaises(SystemExit) as ctx,
        ):
            lock_dev.resolve(self.req)
        message = str(ctx.exception)
        self.assertIn("lock_dev_requirements: pip could not resolve", message)
        self.assertIn(str(self.req), message)
        self.assertIn("Could not find a version", message)

    def test_sorts_case_insensitively_while_preserving_original_casing(self) -> None:
        payload = {
            "install": [
                {"metadata": {"name": "Zlib", "version": "3.0.0"}},
                {"metadata": {"name": "alpha", "version": "1.0.0"}},
                {"metadata": {"name": "Beta", "version": "2.0.0"}},
            ]
        }
        fake = subprocess.CompletedProcess(
            args=["pip"],
            returncode=0,
            stdout=json.dumps(payload),
            stderr="",
        )
        with patch.object(lock_dev.subprocess, "run", return_value=fake):
            self.assertEqual(
                lock_dev.resolve(self.req),
                [
                    ("alpha", "1.0.0"),
                    ("Beta", "2.0.0"),
                    ("Zlib", "3.0.0"),
                ],
            )

    def test_representative_resolution_invokes_pip_dry_run_report(self) -> None:
        payload = {
            "install": [
                {"metadata": {"name": "ruff", "version": "0.17.6"}},
                {"metadata": {"name": "mypy", "version": "2.4.0"}},
                {"metadata": {"name": "typing-extensions", "version": "4.16.0"}},
            ]
        }
        fake = subprocess.CompletedProcess(
            args=["pip"],
            returncode=0,
            stdout=json.dumps(payload),
            stderr="",
        )
        with patch.object(lock_dev.subprocess, "run", return_value=fake) as mock_run:
            result = lock_dev.resolve(self.req)

        self.assertEqual(
            result,
            [
                ("mypy", "2.4.0"),
                ("ruff", "0.17.6"),
                ("typing-extensions", "4.16.0"),
            ],
        )
        mock_run.assert_called_once_with(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--dry-run",
                "--ignore-installed",
                "--quiet",
                "--report",
                "-",
                "-r",
                str(self.req),
            ],
            capture_output=True,
            text=True,
            check=False,
        )


if __name__ == "__main__":
    unittest.main()
