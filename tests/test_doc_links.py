#!/usr/bin/env python3
"""Resolve relative links and fragments in the shipped Markdown docs (issue #137).

Root documents and `docs/*.md` cross-reference each other by relative path and heading
fragment. This module scans inline Markdown links, skips fenced code blocks and inline code
spans, ignores external URLs and `mailto:`, resolves every relative file target from the
linking document's directory, and checks every fragment against GitHub-style heading slugs.

Nothing here touches the network: only local files are opened.

Run: python3 -m unittest discover -s tests -t tests
"""

from __future__ import annotations

import re
import shutil
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
ROOT_DOCUMENTS = ("README.md", "CONTRIBUTING.md", "SECURITY.md", "ARCHITECTURE.md")
LINK_RE = re.compile(r"\]\(\s*(<[^>\s]+>|[^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\s*\)")
HEADING_RE = re.compile(r"^ {0,3}#{1,6}\s+(.*?)\s*#*\s*$")


@dataclass(frozen=True, slots=True)
class LinkTarget:
    """One link destination found outside code."""

    source: Path
    line: int
    target: str


def _fence_marker(line: str) -> tuple[str, int] | None:
    stripped = line.lstrip(" ")
    if len(line) - len(stripped) > 3:
        return None
    if not stripped or stripped[0] not in {"`", "~"}:
        return None
    character = stripped[0]
    count = len(stripped) - len(stripped.lstrip(character))
    if count < 3:
        return None
    return character, count


def _closes_fence(line: str, marker: tuple[str, int]) -> bool:
    stripped = line.lstrip(" ")
    offset = marker[1]
    return not stripped[offset:].strip()


def _blank_inline_code(line: str) -> str:
    """Replace matched backtick code spans with spaces, keeping column positions."""
    chars = list(line)
    index = 0
    while index < len(line):
        if line[index] != "`":
            index += 1
            continue
        run_end = index
        while run_end < len(line) and line[run_end] == "`":
            run_end += 1
        run = run_end - index
        scan = run_end
        closing = -1
        while scan < len(line):
            if line[scan] != "`":
                scan += 1
                continue
            next_end = scan
            while next_end < len(line) and line[next_end] == "`":
                next_end += 1
            if next_end - scan == run:
                closing = next_end
                break
            scan = next_end
        if closing == -1:
            index = run_end
            continue
        for position in range(index, closing):
            chars[position] = " "
        index = closing
    return "".join(chars)


def strip_code(text: str) -> list[str]:
    """Return one line per input line with fenced blocks and inline code blanked out."""
    result: list[str] = []
    fence: tuple[str, int] | None = None
    for line in text.splitlines():
        marker = _fence_marker(line)
        if fence is None:
            if marker is not None:
                fence = marker
                result.append("")
            else:
                result.append(_blank_inline_code(line))
            continue
        if (
            marker is not None
            and marker[0] == fence[0]
            and marker[1] >= fence[1]
            and _closes_fence(line, marker)
        ):
            fence = None
        result.append("")
    return result


def is_external(target: str) -> bool:
    """True for absolute URLs and non-file schemes such as mailto or javascript."""
    if target.startswith("//"):
        return True
    return bool(urlsplit(target).scheme)


def github_slug(heading: str) -> str:
    """Turn heading text into the anchor GitHub generates for it."""
    text = heading.strip().lower()
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    text = text.strip()
    return re.sub(r"\s+", "-", text)


def heading_slugs(text: str) -> set[str]:
    """Return every GitHub heading slug in one Markdown document, including dedup suffixes."""
    slugs: set[str] = set()
    counts: dict[str, int] = {}
    fence: tuple[str, int] | None = None
    for line in text.splitlines():
        marker = _fence_marker(line)
        if fence is None:
            if marker is not None:
                fence = marker
                continue
        else:
            if (
                marker is not None
                and marker[0] == fence[0]
                and marker[1] >= fence[1]
                and _closes_fence(line, marker)
            ):
                fence = None
            continue
        match = HEADING_RE.match(line)
        if not match:
            continue
        base = github_slug(match.group(1))
        occurrence = counts.get(base, 0)
        counts[base] = occurrence + 1
        slugs.add(base if occurrence == 0 else f"{base}-{occurrence}")
    return slugs


def extract_links(path: Path) -> list[LinkTarget]:
    """Return every inline Markdown link target outside fenced blocks and inline code."""
    links: list[LinkTarget] = []
    for line_number, line in enumerate(strip_code(path.read_text(encoding="utf-8")), 1):
        for match in LINK_RE.finditer(line):
            target = match.group(1)
            if target.startswith("<") and target.endswith(">"):
                target = target[1:-1]
            links.append(LinkTarget(source=path, line=line_number, target=target))
    return links


def shipped_documents(root: Path) -> list[Path]:
    """The root documents named by the issue plus every Markdown file under `docs/`."""
    documents = [root / name for name in ROOT_DOCUMENTS if (root / name).is_file()]
    docs = root / "docs"
    if docs.is_dir():
        documents.extend(sorted(docs.glob("*.md")))
    return documents


def check_doc_links(root: Path) -> list[str]:
    """Return one readable problem per unresolved relative file target or fragment."""
    resolved_root = root.resolve()
    problems: list[str] = []
    slug_cache: dict[Path, set[str]] = {}
    for document in shipped_documents(resolved_root):
        for link in extract_links(document):
            target = link.target.strip()
            if not target or is_external(target):
                continue
            source_label = document.relative_to(resolved_root)
            parts = urlsplit(target)
            raw_path = unquote(parts.path)
            fragment = unquote(parts.fragment)
            if not raw_path and not fragment:
                continue
            target_path = document if not raw_path else (document.parent / raw_path).resolve()
            if not target_path.exists():
                problems.append(f"{source_label}:{link.line}: unresolved link target {target}")
                continue
            if not fragment:
                continue
            if not target_path.is_file():
                problems.append(
                    f"{source_label}:{link.line}: unresolved fragment #{fragment} in {target}"
                )
                continue
            slugs = slug_cache.get(target_path)
            if slugs is None:
                slugs = heading_slugs(target_path.read_text(encoding="utf-8"))
                slug_cache[target_path] = slugs
            if fragment not in slugs:
                problems.append(
                    f"{source_label}:{link.line}: unresolved fragment #{fragment} in {target}"
                )
    return problems


class TestDocLinks(unittest.TestCase):
    """The shipped root docs and `docs/` resolve their relative links and fragments."""

    def test_the_committed_documents_resolve_every_relative_link(self) -> None:
        problems = check_doc_links(ROOT)
        self.assertEqual(problems, [], "\n".join(problems))

    def test_inline_code_hostile_example_is_not_treated_as_a_link(self) -> None:
        readme = ROOT / "README.md"
        self.assertIn("[click here](javascript:alert(1))", readme.read_text(encoding="utf-8"))
        targets = [link.target for link in extract_links(readme)]
        self.assertFalse(any(target.startswith("javascript:") for target in targets), targets)

    def test_renaming_a_heading_in_a_copy_reports_the_fragment(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="doc-links-")
        self.addCleanup(temporary.cleanup)
        copy = Path(temporary.name)
        for name in (*ROOT_DOCUMENTS, "action.yml"):
            shutil.copy2(ROOT / name, copy / name)
        shutil.copytree(ROOT / "docs", copy / "docs")
        readme = copy / "README.md"
        text = readme.read_text(encoding="utf-8")
        self.assertIn("\n## Usage\n", text)
        readme.write_text(text.replace("\n## Usage\n", "\n## Use\n", 1), encoding="utf-8")
        problems = check_doc_links(copy)
        self.assertTrue(
            any("README.md:19" in problem and "#usage" in problem for problem in problems),
            "\n".join(problems),
        )

    def test_a_missing_relative_file_is_reported_with_source_and_line(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="doc-links-missing-")
        self.addCleanup(temporary.cleanup)
        copy = Path(temporary.name)
        for name in ROOT_DOCUMENTS:
            shutil.copy2(ROOT / name, copy / name)
        shutil.copytree(ROOT / "docs", copy / "docs")
        (copy / "CONTRIBUTING.md").unlink()
        problems = check_doc_links(copy)
        self.assertTrue(
            any("README.md:19" in problem and "CONTRIBUTING.md" in problem for problem in problems),
            "\n".join(problems),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
