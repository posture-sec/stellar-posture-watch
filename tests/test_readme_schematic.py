"""The README schematic lists shipped scripts with descriptions (#128)."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReadmeSchematicTest(unittest.TestCase):
    def test_schematic_names_exactly_the_scripts_on_disk(self) -> None:
        text = (ROOT / "README.md").read_text()
        block = next(
            block for block in re.findall(r"```[^\n]*\n(.*?)```", text, re.S) if "scripts/" in block
        )
        described = {}
        in_scripts = False
        for line in block.splitlines():
            if line == "scripts/":
                in_scripts = True
                continue
            if in_scripts and line.startswith("  "):
                match = re.fullmatch(r"  (\S+)\s+(\S.*)", line)
                self.assertIsNotNone(match, f"missing script description: {line}")
                assert match is not None
                described[match[1]] = match[2]
                self.assertTrue((ROOT / "scripts" / match[1]).is_file(), match[1])
            elif line:
                in_scripts = False
                self.assertTrue((ROOT / line.split()[0]).exists(), line)
        shipped = {p.name for p in (ROOT / "scripts").iterdir() if p.is_file()}
        self.assertEqual(set(described), shipped)
