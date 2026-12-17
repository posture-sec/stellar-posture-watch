"""Issue #246: pin boundary behaviour of render_report._snapshot."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import render_report  # noqa: E402


class TestSnapshot(unittest.TestCase):
    """Focused boundary and contract tests for render_report._snapshot."""

    def test_missing_snapshot_key_returns_empty_dict(self) -> None:
        self.assertEqual(render_report._snapshot({}), {})

    def test_none_snapshot_returns_empty_dict(self) -> None:
        self.assertEqual(render_report._snapshot({"snapshot": None}), {})

    def test_non_dict_snapshot_values_return_empty_dict(self) -> None:
        for bad in ("not-a-dict", 42, ["id"], True):
            with self.subTest(snapshot=bad):
                self.assertEqual(render_report._snapshot({"snapshot": bad}), {})

    def test_empty_dict_snapshot_returns_same_dict(self) -> None:
        snap: dict[str, object] = {}
        result = render_report._snapshot({"snapshot": snap})
        self.assertIs(result, snap)
        self.assertEqual(result, {})

    def test_representative_snapshot_dict_is_returned_verbatim(self) -> None:
        snap = {
            "id": "GAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAWHF",
            "ledger": 5551541,
            "thresholds": {"low": 1, "medium": 2, "high": 3},
        }
        result = render_report._snapshot({"id": snap["id"], "snapshot": snap})
        self.assertIs(result, snap)
        self.assertEqual(result["ledger"], 5551541)


if __name__ == "__main__":
    unittest.main()
