#!/usr/bin/env python3
"""Focused boundary tests for `hashes_for` in scripts/lock_dev_requirements.py."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import unittest
from pathlib import Path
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


def _json_response(payload: object) -> io.BytesIO:
    return io.BytesIO(json.dumps(payload).encode("utf-8"))


class TestHashesForBoundary(unittest.TestCase):
    def test_empty_urls_raises_system_exit(self) -> None:
        with (
            patch.object(
                lock_dev.urllib.request,
                "urlopen",
                return_value=_json_response({"urls": []}),
            ),
            self.assertRaises(SystemExit) as ctx,
        ):
            lock_dev.hashes_for("ruff", "0.17.6")
        self.assertEqual(
            str(ctx.exception),
            "lock_dev_requirements: no published files for ruff==0.17.6",
        )

    def test_single_published_file_returns_single_digest(self) -> None:
        payload = {"urls": [{"digests": {"sha256": "abc123"}}]}
        with patch.object(
            lock_dev.urllib.request,
            "urlopen",
            return_value=_json_response(payload),
        ):
            self.assertEqual(lock_dev.hashes_for("pathspec", "1.1.1"), ["abc123"])

    def test_duplicate_digests_are_deduplicated_and_sorted(self) -> None:
        payload = {
            "urls": [
                {"digests": {"sha256": "ffff"}},
                {"digests": {"sha256": "aaaa"}},
                {"digests": {"sha256": "ffff"}},
            ]
        }
        with patch.object(
            lock_dev.urllib.request,
            "urlopen",
            return_value=_json_response(payload),
        ):
            self.assertEqual(lock_dev.hashes_for("mypy", "2.4.0"), ["aaaa", "ffff"])

    def test_representative_release_fetches_expected_pypi_url_and_sorts_digests(self) -> None:
        payload = {
            "urls": [
                {"digests": {"sha256": "9d44ef21"}},
                {"digests": {"sha256": "0692088e"}},
                {"digests": {"sha256": "435241c6"}},
            ]
        }
        with patch.object(
            lock_dev.urllib.request,
            "urlopen",
            return_value=_json_response(payload),
        ) as mock_open:
            digests = lock_dev.hashes_for("ruff", "0.17.6")

        self.assertEqual(digests, ["0692088e", "435241c6", "9d44ef21"])
        mock_open.assert_called_once_with(
            "https://pypi.org/pypi/ruff/0.17.6/json",
            timeout=30,
        )


if __name__ == "__main__":
    unittest.main()
