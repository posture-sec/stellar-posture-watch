#!/usr/bin/env python3
"""The site builder's pinned Gauge commit must be a commit this repository
actually pins (issue #147).

`site/index.html:261` is the builder's Gauge input default and `site/assets/site.js:16` is its
fallback when the input is empty. Both must be the 40-character lowercase hex sha the repository
pins in `example/workflow.yml:49`; neither may be `e6f47b2c019a3d4e5f6a7b8c9d0e1f2a3b4c5d6e`,
a 40-hex string that passes the shape check but names no commit. The emitter at
`site/assets/site.js:63` is unchanged; only the default moves.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "site" / "index.html"
SITE_JS = ROOT / "site" / "assets" / "site.js"
EXAMPLE = ROOT / "example" / "workflow.yml"

HEX40 = re.compile(r"[0-9a-f]{40}")
BAD_SHA = "e6f47b2c019a3d4e5f6a7b8c9d0e1f2a3b4c5d6e"
GAUGE_REF = re.compile(r"^\s*gauge-ref:\s*([0-9a-f]{40})\s*$", re.MULTILINE)


def builder_default() -> str:
    source = INDEX.read_text(encoding="utf-8")
    match = re.search(r'<input[^>]*id="builder-ref"[^>]*value="([0-9a-f]{40})"', source)
    if match is None:
        raise AssertionError("site/index.html has no builder-ref input carrying a 40-hex value")
    return match.group(1)


def site_fallback() -> str:
    source = SITE_JS.read_text(encoding="utf-8")
    match = re.search(r'value\.trim\(\) \|\| "([0-9a-f]{40})"', source)
    if match is None:
        raise AssertionError("site/assets/site.js has no fallback 40-hex ref")
    return match.group(1)


def pinned_gauge_ref() -> str:
    matches = GAUGE_REF.findall(EXAMPLE.read_text(encoding="utf-8"))
    if len(matches) != 1:
        raise AssertionError(f"example/workflow.yml has {len(matches)} gauge-ref values: {matches}")
    return matches[0]


class TestSiteDefaultRef(unittest.TestCase):
    def test_index_default_is_40_lowercase_hex_and_is_the_pinned_commit(self) -> None:
        value = builder_default()
        self.assertTrue(HEX40.fullmatch(value), value)
        self.assertEqual(value, pinned_gauge_ref())

    def test_site_js_fallback_is_40_lowercase_hex_and_is_the_pinned_commit(self) -> None:
        value = site_fallback()
        self.assertTrue(HEX40.fullmatch(value), value)
        self.assertEqual(value, pinned_gauge_ref())

    def test_both_defaults_agree_with_each_other_and_with_example_workflow(self) -> None:
        index = builder_default()
        fallback = site_fallback()
        pinned = pinned_gauge_ref()
        self.assertEqual(index, fallback)
        self.assertEqual(fallback, pinned)

    def test_no_stale_placeholder_remains_anywhere_under_site(self) -> None:
        for path in sorted((ROOT / "site").rglob("*")):
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            self.assertNotIn(
                BAD_SHA,
                text,
                f"{path.relative_to(ROOT)} still carries the placeholder sha {BAD_SHA}",
            )


if __name__ == "__main__":
    unittest.main()
