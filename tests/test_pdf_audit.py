"""所有 PDF 都在内存或临时目录合成。"""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools import pdf_audit


pdf = pdf_audit.pdf


@unittest.skipIf(pdf is None, "可选依赖 PyMuPDF 未安装")
class AuditTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "private-file.pdf"
        with pdf.open() as doc:
            page = doc.new_page(width=300, height=200)
            page.insert_text((25, 30), "private-text TODO", fontsize=12)
            page.insert_text((25, 50), "tiny", fontsize=6)
            image = pdf.Pixmap(pdf.csRGB, pdf.IRect(0, 0, 30, 20), False)
            image.clear_with(20)
            page = doc.new_page(width=300, height=200)
            page.insert_image(page.rect, pixmap=image)
            page.set_rotation(90)
            doc.new_page()
            page = doc.new_page()
            page.draw_rect(pdf.Rect(10, 10, 30, 30))
            doc[0].insert_link({"kind": pdf.LINK_GOTO, "from": pdf.Rect(20, 10, 90, 35), "page": 1})
            doc[0].insert_link({"kind": pdf.LINK_URI, "from": pdf.Rect(20, 40, 90, 55),
                                "uri": "https://example.org/private-link"})
            doc.set_toc([[1, "private-bookmark", 1]])
            doc.save(str(self.path))

    def cli(self, *options):
        return subprocess.run(
            [sys.executable, "-B", "-X", "utf8", pdf_audit.__file__, str(self.path), *options],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )

    def test_statistics_and_privacy(self):
        before = self.path.read_bytes()
        result = self.cli("--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, self.path.read_bytes())
        self.assertNotIn("private-", result.stdout + result.stderr)
        self.assertNotIn(self.path.parent.name, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["bookmarks"], 1)
        self.assertEqual(report["internal_links"], 1)
        self.assertEqual((report["total_links"], report["uri_links"]), (2, 1))
        self.assertEqual(report["invalid_internal_bookmarks"], [])
        text, image, blank, drawing = report["pages"]
        self.assertEqual(text["flags"], ["small_text", "placeholder"])
        self.assertEqual(text["min_pt"], 6)
        self.assertEqual(text["median_pt"], 9)
        self.assertEqual(text["placeholder_hits"], 1)
        self.assertEqual(image["largest_image_pct"], 100)
        self.assertEqual(image["flags"], ["no_text", "large_image"])
        self.assertIsNone(image["min_pt"])
        self.assertIn("possible_blank", blank["flags"])
        self.assertEqual(drawing["flags"], ["no_text"])

    def test_page_range_and_threshold(self):
        result = self.cli("--pages", "3-4,1,3", "--min-font", "6", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual([p["page"] for p in report["pages"]], [1, 3, 4])
        self.assertEqual(report["pages"][0]["flags"], ["placeholder"])
        self.assertEqual(report["pages"][0]["invalid_internal_links"], 0)
        for invalid in ("0", "", "3-2", "1,", "1-5", "1-1000000000"):
            with self.assertRaises(ValueError):
                pdf_audit.page_numbers(invalid, 4)

    def test_summary_and_invalid_file(self):
        summary = self.cli("--pages", "1")
        self.assertEqual(summary.returncode, 0, summary.stderr)
        self.assertIn("1/4", summary.stdout)
        self.assertNotIn("private-", summary.stdout)
        self.assertTrue(pdf_audit.bad_target({"page": 4}, 4))
        self.assertTrue(pdf_audit.bad_target({"page": -1}, 4))
        self.assertFalse(pdf_audit.bad_target({"page": 3}, 4))
        self.path.write_bytes(b"private-test: invalid PDF")
        result = self.cli("--json")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("private-", result.stderr)
        self.assertNotIn(self.path.parent.name, result.stderr)
