"""Check local documentation targets and reproducible examples without a network."""

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class DocsTest(unittest.TestCase):
    def test_local_links(self):
        pages = list(ROOT.glob("*.md"))
        for name in ("docs", "templates", "prompts", "examples", "study", "evaluation"):
            pages.extend((ROOT / name).rglob("*.md"))
        for page in pages:
            content = page.read_text(encoding="utf-8")
            for link in re.findall(r"\]\(([^)\s]+)\)", content):
                if link.startswith(("http:", "https:", "#")):
                    continue
                with self.subTest(page=page.name, link=link):
                    target = (page.parent / link.split("#")[0]).resolve()
                    self.assertTrue(target.is_relative_to(ROOT))
                    self.assertTrue(target.exists())
                    if "#" in link and target.suffix == ".md":
                        # The linked sections use plain Chinese/Latin headings.
                        # Ignore headings in the example AGENTS.md block.
                        raw = re.sub(r"(?ms)^~~~.*?^~~~\s*$", "", target.read_text("utf8"))
                        headings = re.findall(r"^#{1,6} (.+)$", raw, re.M)
                        fragments = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-")
                                     for h in headings}
                        self.assertIn(link.split("#", 1)[1], fragments)

    def test_tool_guide_python_syntax(self):
        # Keep the offline suite independent of the optional research packages.
        for path in (ROOT / "docs").glob("tools-*.md"):
            for index, block in enumerate(re.findall(
                    r"^~~~python\n(.*?)^~~~", path.read_text("utf8"), re.M | re.S), 1):
                with self.subTest(page=path.name, block=index):
                    compile(block, f"{path.name}#{index}", "exec")

    def test_readme_inventory(self):
        text = (ROOT / "README.md").read_text("utf8")
        guides = list((ROOT / "docs").glob("[0-9][0-9]-*.md"))
        forms = list((ROOT / "templates").glob("*.md"))
        prompts = sum(p.read_text("utf8").count("\n## ") for p in (ROOT / "prompts").glob("*.md"))
        self.assertIn(f"{len(guides)} 篇指南", text)
        self.assertIn(f"{len(forms)} 份工作表", text)
        self.assertIn(f"{prompts} 组协作提示词", text)

    def test_review_numbers(self):
        checks = (ROOT / "docs" / "writing-checklist.md").read_text("utf8")
        ids = re.findall(r"^\| (\d\d) \|", checks, re.M)
        self.assertEqual(ids, [f"{i:02d}" for i in range(1, 32)])
