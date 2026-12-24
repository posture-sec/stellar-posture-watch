#!/usr/bin/env python3
"""Integrity checks for the static site under `site/` (issue #134).

`site/index.html` is what `.github/workflows/pages.yml` uploads to GitHub Pages, so a
renamed asset, a dropped section or a stale `#fragment` ships a broken public page with a
green deployment. This module parses the page with the standard library, resolves every
relative target under `site/`, and checks every fragment against the ids in the document.

Nothing here touches the network: the checker reads only local files.

Run: python3 -m unittest discover -s tests -t tests
"""

from __future__ import annotations

import shutil
import tempfile
import unittest
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
INDEX = SITE / "index.html"
NAV_FRAGMENTS = ("overview", "pipeline", "builder", "specs", "security", "faq")


@dataclass(frozen=True, slots=True)
class Reference:
    """One URL-bearing attribute found in the parsed page."""

    line: int
    tag: str
    attribute: str
    value: str


class SiteDocument(HTMLParser):
    """Collect ids, URL-bearing attributes and the header navigation links."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.references: list[Reference] = []
        self.ids: set[str] = set()
        self.nav_hrefs: list[Reference] = []
        self._nav_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        line = self.getpos()[0]
        attributes = dict(attrs)
        identifier = attributes.get("id")
        if identifier:
            self.ids.add(identifier)
        if tag == "nav":
            self._nav_depth += 1
        for attribute in ("href", "src"):
            value = attributes.get(attribute)
            if value is not None:
                reference = Reference(line, tag, attribute, value)
                self.references.append(reference)
                if tag == "a" and attribute == "href" and self._nav_depth > 0:
                    self.nav_hrefs.append(reference)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag == "nav" and self._nav_depth > 0:
            self._nav_depth -= 1


def parse_document(html: str) -> SiteDocument:
    """Parse one HTML page into a `SiteDocument`."""
    document = SiteDocument()
    document.feed(html)
    document.close()
    return document


def is_external(value: str) -> bool:
    """True for absolute URLs and non-file schemes such as mailto, data and javascript."""
    stripped = value.strip()
    if stripped.startswith("//"):
        return True
    return bool(urlsplit(stripped).scheme)


def _document_ids(path: Path) -> set[str]:
    return parse_document(path.read_text(encoding="utf-8")).ids


def check_site(site_root: Path) -> list[str]:
    """Return one readable problem per broken relative target or fragment under `site_root`."""
    root = site_root.resolve()
    index = root / "index.html"
    if not index.is_file():
        return [f"{index}: missing index.html"]
    document = parse_document(index.read_text(encoding="utf-8"))
    problems: list[str] = []
    for reference in document.references:
        value = reference.value.strip()
        if not value or is_external(value):
            continue
        location = f"{index.relative_to(root)}:{reference.line}"
        parts = urlsplit(value)
        raw_path = unquote(parts.path)
        fragment = unquote(parts.fragment)
        if not raw_path:
            if fragment and fragment not in document.ids:
                problems.append(f"{location}: fragment #{fragment} has no matching id")
            continue
        if raw_path.startswith("/"):
            target = (root / raw_path.lstrip("/")).resolve()
        else:
            target = (index.parent / raw_path).resolve()
        if not target.is_relative_to(root):
            problems.append(f"{location}: relative target {value} escapes site/")
            continue
        if not target.exists():
            problems.append(f"{location}: relative target {value} does not exist under site/")
            continue
        if fragment:
            if target == index.resolve():
                ids = document.ids
            elif target.is_file() and target.suffix.lower() in {".html", ".htm"}:
                ids = _document_ids(target)
            else:
                ids = set()
            if fragment not in ids:
                problems.append(f"{location}: fragment #{fragment} has no matching id in {value}")
    return problems


class TestSiteIntegrity(unittest.TestCase):
    """The published `site/` tree stays internally consistent."""

    def copy_site(self) -> Path:
        temporary = tempfile.TemporaryDirectory(prefix="site-integrity-")
        self.addCleanup(temporary.cleanup)
        destination = Path(temporary.name) / "site"
        shutil.copytree(SITE, destination)
        return destination

    def test_the_committed_site_has_no_broken_targets(self) -> None:
        problems = check_site(SITE)
        self.assertEqual(problems, [], "\n".join(problems))

    def test_the_six_nav_links_point_at_existing_ids(self) -> None:
        document = parse_document(INDEX.read_text(encoding="utf-8"))
        expected = {f"#{fragment}" for fragment in NAV_FRAGMENTS}
        self.assertEqual({reference.value for reference in document.nav_hrefs}, expected)
        for fragment in NAV_FRAGMENTS:
            self.assertIn(fragment, document.ids)

    def test_renaming_an_id_reports_the_stale_fragment(self) -> None:
        copied = self.copy_site()
        index = copied / "index.html"
        html = index.read_text(encoding="utf-8")
        self.assertIn('id="faq"', html)
        index.write_text(html.replace('id="faq"', 'id="faq-renamed"', 1), encoding="utf-8")
        problems = check_site(copied)
        self.assertTrue(
            any("#faq" in problem and "no matching id" in problem for problem in problems),
            "\n".join(problems),
        )

    def test_deleting_a_relative_asset_reports_its_path(self) -> None:
        copied = self.copy_site()
        (copied / "assets" / "site.css").unlink()
        problems = check_site(copied)
        self.assertTrue(
            any("assets/site.css" in problem for problem in problems),
            "\n".join(problems),
        )

    def test_external_urls_mailto_data_and_javascript_are_skipped(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="site-external-")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        (root / "index.html").write_text(
            '<a href="https://example.invalid/page">https</a>\n'
            '<a href="//cdn.example.invalid/app.js">protocol relative</a>\n'
            '<a href="mailto:security@example.invalid">mail</a>\n'
            '<img src="data:image/png;base64,AAAA" alt="inline">\n'
            '<a href="javascript:void(0)">script</a>\n',
            encoding="utf-8",
        )
        self.assertEqual(check_site(root), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
