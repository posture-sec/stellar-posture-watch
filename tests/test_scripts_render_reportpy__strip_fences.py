#!/usr/bin/env python3
"""Focused boundary tests for _strip_fences() in scripts/render_report.py (issue #239)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import render_report  # noqa: E402


class TestStripFences(unittest.TestCase):
    """Pin boundary and representative behaviour of render_report._strip_fences()."""

    def test_empty_string_returns_empty_string(self) -> None:
        self.assertEqual(render_report._strip_fences(""), "")

    def test_plain_text_without_fences_is_returned_verbatim(self) -> None:
        text = "Header\nInline `code` and ``double`` ticks.\n<!-- posture-watch:state v1 W10 -->\n"
        self.assertEqual(render_report._strip_fences(text), text)

    def test_two_character_delimiters_are_not_treated_as_fences(self) -> None:
        backticks = "before\n``\nkeep me\n``\nafter\n"
        tildes = "before\n~~\nkeep me\n~~\nafter\n"
        self.assertEqual(render_report._strip_fences(backticks), backticks)
        self.assertEqual(render_report._strip_fences(tildes), tildes)

    def test_indented_fence_is_not_stripped(self) -> None:
        indented = "before\n  ```\nkeep me\n  ```\nafter\n"
        self.assertEqual(render_report._strip_fences(indented), indented)

    def test_backtick_fence_with_info_string_is_stripped(self) -> None:
        text = "before\n```markdown\n<!-- posture-watch:state v1 W10 -->\n```\nafter\n"
        self.assertEqual(render_report._strip_fences(text), "before\n\nafter\n")

    def test_tilde_fence_is_stripped(self) -> None:
        text = "before\n~~~text\n<!-- posture-watch:state v1 W10 -->\n~~~\nafter\n"
        self.assertEqual(render_report._strip_fences(text), "before\n\nafter\n")

    def test_longer_closing_fence_closes_shorter_opening_fence(self) -> None:
        backtick_text = "start\n```\ninside\n`````\nend"
        tilde_text = "start\n~~~\ninside\n~~~~~\nend"
        self.assertEqual(render_report._strip_fences(backtick_text), "start\n\nend")
        self.assertEqual(render_report._strip_fences(tilde_text), "start\n\nend")

    def test_shorter_closing_fence_does_not_close_longer_opening_fence(self) -> None:
        text = "before\n````\nfirst\n```\nstill inside\n````\nafter"
        self.assertEqual(render_report._strip_fences(text), "before\n\nafter")

    def test_mismatched_fence_character_does_not_close_block(self) -> None:
        backtick_open = "before\n```\ninside\n~~~\nstill inside\n```\nafter"
        tilde_open = "before\n~~~\ninside\n```\nstill inside\n~~~\nafter"
        self.assertEqual(render_report._strip_fences(backtick_open), "before\n\nafter")
        self.assertEqual(render_report._strip_fences(tilde_open), "before\n\nafter")

    def test_unterminated_backtick_and_tilde_fences_consume_to_end(self) -> None:
        marker = f"{render_report.MARKER_PREFIX}W10{render_report.MARKER_SUFFIX}"
        self.assertEqual(render_report._strip_fences(f"before\n```\n{marker}\n"), "before\n")
        self.assertEqual(render_report._strip_fences(f"before\n~~~\n{marker}\n"), "before\n")

    def test_multiple_fences_preserve_text_before_between_and_after(self) -> None:
        text = "one\n```\na\n```\ntwo\n~~~\nb\n~~~\nthree"
        self.assertEqual(render_report._strip_fences(text), "one\n\ntwo\n\nthree")

    def test_representative_body_strips_fenced_marker_and_keeps_live_marker(self) -> None:
        fake_finding: render_report.Finding = {
            "account": "GFAKE",
            "fingerprint": "a" * 64,
            "message": "fake",
            "rule": "fake-rule",
            "severity": "warn",
        }
        live_finding: render_report.Finding = {
            "account": "GLIVE",
            "fingerprint": "b" * 64,
            "message": "account missing",
            "rule": "acct-missing",
            "severity": "high",
        }
        fake_payload, _ = render_report.encode_state([fake_finding])
        live_payload, _ = render_report.encode_state([live_finding])
        fake_marker = f"{render_report.MARKER_PREFIX}{fake_payload}{render_report.MARKER_SUFFIX}"
        live_marker = f"{render_report.MARKER_PREFIX}{live_payload}{render_report.MARKER_SUFFIX}"

        body = f"Example:\n```md\n{fake_marker}\n```\n\nFooter\n{live_marker}\n"
        stripped = render_report._strip_fences(body)

        self.assertNotIn(fake_marker, stripped)
        self.assertIn("Example:\n", stripped)
        self.assertIn("Footer\n", stripped)
        self.assertIn(live_marker, stripped)
        self.assertEqual(render_report.decode_state(stripped), [live_finding])


if __name__ == "__main__":
    unittest.main()
