"""Issue #255: pin boundary behaviour of END in scripts/roadmap_progress.py.

END is the closing HTML comment sentinel that bounds the generated progress
table in ROADMAP.md. replace_block() and main() depend on its exact value to
replace only the generated block and refuse files missing the closing marker.
No production code is modified; escaping and the hidden state comment in
render_report.py are unaffected.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import roadmap_progress  # noqa: E402


class TestRoadmapProgressEndBoundary(unittest.TestCase):
    """Focused boundary and representative tests for roadmap_progress.END."""

    def test_representative_end_constant_value(self) -> None:
        self.assertEqual(roadmap_progress.END, "<!-- PROGRESS:END -->")
        self.assertNotEqual(roadmap_progress.END, roadmap_progress.START)

    def test_representative_replace_block_preserves_head_and_tail(self) -> None:
        text = (
            "# ROADMAP\n\n"
            f"{roadmap_progress.START}\n"
            "stale table\n"
            f"{roadmap_progress.END}\n\n"
            "## Changelog\n"
        )
        updated = roadmap_progress.replace_block(text, "| new | table |")
        self.assertEqual(
            updated,
            "# ROADMAP\n\n"
            f"{roadmap_progress.START}\n"
            "| new | table |\n"
            f"{roadmap_progress.END}\n\n"
            "## Changelog\n",
        )

    def test_boundary_empty_block_and_eof_end_marker(self) -> None:
        text = f"prefix\n{roadmap_progress.START}{roadmap_progress.END}"
        updated = roadmap_progress.replace_block(text, "body")
        self.assertEqual(
            updated,
            f"prefix\n{roadmap_progress.START}\nbody\n{roadmap_progress.END}",
        )

    def test_boundary_duplicate_end_marker_partitions_at_first(self) -> None:
        text = (
            f"{roadmap_progress.START}\nold\n{roadmap_progress.END}\n"
            f"after first\n{roadmap_progress.END}\n"
        )
        updated = roadmap_progress.replace_block(text, "fresh")
        self.assertEqual(
            updated,
            f"{roadmap_progress.START}\nfresh\n{roadmap_progress.END}\n"
            f"after first\n{roadmap_progress.END}\n",
        )

    def test_boundary_missing_or_malformed_end_refused_by_main(self) -> None:
        cases = (
            ("missing", f"### Phase 0: Seed\n- [x] **0.1** Task.\n{roadmap_progress.START}\n"),
            (
                "extra_space",
                f"### Phase 0: Seed\n- [x] **0.1** Task.\n"
                f"{roadmap_progress.START}\n<!-- PROGRESS:END  -->\n",
            ),
            (
                "wrong_case",
                f"### Phase 0: Seed\n- [x] **0.1** Task.\n"
                f"{roadmap_progress.START}\n<!-- progress:end -->\n",
            ),
        )
        with tempfile.TemporaryDirectory() as tmp:
            for label, content in cases:
                with self.subTest(case=label):
                    roadmap = Path(tmp) / f"{label}.md"
                    roadmap.write_text(content, encoding="utf-8")
                    with self.assertRaises(SystemExit) as ctx:
                        roadmap_progress.main(["--check", str(roadmap)])
                    self.assertIn(roadmap_progress.END, str(ctx.exception))

    def test_representative_main_roundtrip_with_end_marker(self) -> None:
        content = (
            "### Phase 0: Seed\n\n"
            "- [x] **0.1** Done.\n"
            "- [ ] **0.2** Open.\n\n"
            f"{roadmap_progress.START}\n"
            "stale\n"
            f"{roadmap_progress.END}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            roadmap = Path(tmp) / "ROADMAP.md"
            roadmap.write_text(content, encoding="utf-8")
            self.assertEqual(roadmap_progress.main([str(roadmap)]), 0)
            self.assertEqual(roadmap_progress.main(["--check", str(roadmap)]), 0)
            written = roadmap.read_text(encoding="utf-8")
            self.assertIn(roadmap_progress.END, written)
            self.assertNotIn("stale", written)


if __name__ == "__main__":
    unittest.main()
