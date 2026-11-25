import re
import unittest
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ArchitectureOwnershipTests(unittest.TestCase):
    def test_each_runtime_module_has_exactly_one_documented_owner(self):
        source_modules = {
            path.relative_to(ROOT).as_posix()
            for path in (ROOT / "src").rglob("*.py")
            if path.name != "__init__.py"
        }
        architecture = (ROOT / "docs" / "architecture.md").read_text(
            encoding="utf-8"
        )
        owners = re.findall(
            r"^\|[^|]*\|\s*`(src/[^`]+\.py)`\s*\|",
            architecture,
            flags=re.MULTILINE,
        )
        owner_counts = Counter(owners)

        self.assertEqual(
            set(owner_counts),
            source_modules,
            "Every runtime module must appear in the architecture ownership table.",
        )
        self.assertTrue(
            all(count == 1 for count in owner_counts.values()),
            "A runtime module must have exactly one documented owner.",
        )
