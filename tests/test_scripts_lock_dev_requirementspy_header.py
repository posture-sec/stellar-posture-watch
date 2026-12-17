#!/usr/bin/env python3
"""Focused boundary tests for HEADER in scripts/lock_dev_requirements.py (issue #208)."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "lock_dev_requirements.py"

_spec = importlib.util.spec_from_file_location("lock_dev_requirements_header_test", SCRIPT)
assert _spec and _spec.loader
lock_dev = importlib.util.module_from_spec(_spec)
sys.modules["lock_dev_requirements_header_test"] = lock_dev
_spec.loader.exec_module(lock_dev)


class HeaderContract(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = TemporaryDirectory()
        self.tmp = Path(self._directory.name)

    def tearDown(self) -> None:
        self._directory.cleanup()

    def test_header_is_comment_only_and_newline_terminated(self) -> None:
        self.assertIsInstance(lock_dev.HEADER, str)
        self.assertTrue(lock_dev.HEADER.endswith("\n"))
        self.assertFalse(lock_dev.HEADER.startswith("\n"))
        lines = lock_dev.HEADER.splitlines()
        self.assertGreater(len(lines), 0)
        for line in lines:
            self.assertTrue(line.startswith("#"), f"non-comment header line: {line!r}")

    def test_header_names_contract_and_produces_no_parsed_pins(self) -> None:
        self.assertIn("requirements-dev.txt", lock_dev.HEADER)
        self.assertIn("--require-hashes", lock_dev.HEADER)
        self.assertIn("scripts/lock_dev_requirements.py", lock_dev.HEADER)

        header_only = self.tmp / "header-only.lock.txt"
        header_only.write_text(lock_dev.HEADER, encoding="utf-8")
        self.assertEqual(lock_dev.locked(header_only), [])
        self.assertEqual(lock_dev.pinned(header_only), [])

    def test_render_with_zero_packages_emits_only_header_boundary(self) -> None:
        req_file = self.tmp / "requirements-dev.txt"
        req_file.write_text("", encoding="utf-8")
        with mock.patch.object(lock_dev, "resolve", return_value=[]):
            rendered = lock_dev.render(req_file)

        self.assertEqual(rendered, lock_dev.HEADER)

    def test_render_with_packages_prefixes_header_verbatim(self) -> None:
        req_file = self.tmp / "requirements-dev.txt"
        req_file.write_text("ruff==0.17.6\n", encoding="utf-8")
        with (
            mock.patch.object(lock_dev, "resolve", return_value=[("ruff", "0.17.6")]),
            mock.patch.object(lock_dev, "hashes_for", return_value=["aaa111", "bbb222"]),
        ):
            rendered = lock_dev.render(req_file)

        self.assertTrue(rendered.startswith(f"{lock_dev.HEADER}\n"))
        self.assertIn("ruff==0.17.6 \\\n", rendered)
        self.assertIn("    --hash=sha256:aaa111 \\\n", rendered)
        self.assertIn("    --hash=sha256:bbb222\n", rendered)


if __name__ == "__main__":
    unittest.main()
