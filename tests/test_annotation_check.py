"""临时合成两版 PDF，覆盖纯批注、正文变化、导航退化和输入错误。"""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools import annotation_check as checker
from tools import pdf_audit


pdf = checker.pdf


@unittest.skipIf(pdf is None, "可选依赖 PyMuPDF 未安装")
class AnnotationCheckTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.before = Path(folder.name) / "private-source.pdf"
        self.after = Path(folder.name) / "private-markup.pdf"
        with pdf.open() as doc:
            for i in range(3):
                page = doc.new_page(width=300, height=200)
                page.insert_text((20, 40), f"private-text {i}")
            doc.set_toc([[1, "private-bookmark", 1], [2, "private-child", 2]])
            doc[0].insert_link({"kind": pdf.LINK_GOTO, "from": pdf.Rect(20, 23, 93, 50), "page": 1})
            doc[1].add_text_annot((20, 75), "private-existing")
            doc.save(self.before)

    def mark(self, doc):
        page = doc[0]
        page.add_highlight_annot(page.search_for("private-text"))
        page = doc[2]
        note = page.add_text_annot((120, 130), "private-note")
        note.set_info(title="private-author")
        note.update()

    def cli(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", checker.__file__, str(self.before),
             str(self.after), *args], capture_output=True, encoding="utf8",
        )
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        self.assertNotIn("private-", result.stdout + result.stderr)
        self.assertNotIn(self.before.parent.name, result.stdout + result.stderr)
        return result.stdout

    def test_marks_and_extra_bookmarks(self):
        with pdf.open(self.before) as doc:
            self.mark(doc)
            doc.set_toc([[1, "private-guide", 3]] + doc.get_toc())
            doc.save(self.after)
        inputs = (self.before.read_bytes(), self.after.read_bytes())
        r = json.loads(self.cli("--pages", "3,1-1,1", "--json"))
        self.assertTrue(r["passed"])
        self.assertTrue(r["bookmarks_preserved"])
        self.assertEqual((r["bookmarks_before"], r["bookmarks_after"]), (2, 3))
        self.assertEqual((r["links_before"], r["links_after"]), (1, 1))
        self.assertEqual((r["annotations_before"], r["annotations_after"]), (1, 3))
        self.assertEqual((r["added"], r["removed"]), (2, 0))
        self.assertEqual(r["added_pages"], [1, 3])
        self.assertEqual(r["visible_pages"], [1, 3])
        self.assertIn("通过", self.cli())
        self.assertEqual(inputs, (self.before.read_bytes(), self.after.read_bytes()))
        mismatch = json.loads(self.cli("--pages", "1,2", "--json", code=1))
        self.assertIn("expected", mismatch["issues"])
        self.assertEqual([c["page"] for c in mismatch["changes"] if "expected" in c["flags"]], [2, 3])

    def test_named_targets_and_uri_changes(self):
        with pdf.open(self.before) as doc:
            link = doc[0].get_links()[0]
            names = f"<< /Dests << /Names [(jump) [{doc[1].xref} 0 R /XYZ 0 100 0]] >> >>"
            doc.xref_set_key(doc.pdf_catalog(), "Names", names)
            doc.xref_set_key(link["xref"], "A", "<< /S /GoTo /D (jump) >>")
            doc[1].insert_link({"kind": pdf.LINK_URI, "from": pdf.Rect(25, 50, 90, 65),
                                "uri": "https://example.org/private-start"})
            raw = doc.tobytes()
        self.before.write_bytes(raw)
        with pdf.open(self.before) as doc:
            self.assertEqual(doc[0].get_links()[0]["kind"], pdf.LINK_NAMED)
            audit = pdf_audit.audit(doc, range(1, 4), 8)
            self.assertEqual((audit["internal_links"], audit["uri_links"]), (1, 1))
            self.mark(doc)
            doc.save(self.after)
        report = json.loads(self.cli("--json"))
        self.assertEqual([report[k + "_before"] for k in ("links", "internal", "uri")], [2, 1, 1])
        for target in ["name", "uri"]:
            with pdf.open(self.before) as doc:
                self.mark(doc)
                if target == "name":
                    names = f"<< /Dests << /Names [(jump) [{doc[2].xref} 0 R /XYZ 0 100 0]] >> >>"
                    doc.xref_set_key(doc.pdf_catalog(), "Names", names)
                else:
                    page = doc[1]
                    link = page.get_links()[0]
                    link["uri"] = "https://example.org/private-other"
                    page.update_link(link)
                doc.save(self.after)
            self.assertIn("links", json.loads(self.cli("--json", code=1))["issues"])

    def test_body_changes_even_outside_expected(self):
        with pdf.open(self.before) as doc:
            self.mark(doc)
            doc[1].insert_text((20, 160), "private-insertion")
            doc[2].draw_line((5, 5), (270, 155))
            doc.save(self.after)
        r = json.loads(self.cli("--pages", "1,3", "--json", code=1))
        self.assertFalse(r["passed"])
        self.assertIn("text", r["issues"])
        self.assertIn("render", r["issues"])
        self.assertIn("visibility", r["issues"])
        self.assertIn("render", r["changes"][-1]["flags"])
        self.assertNotIn("text", r["changes"][-1]["flags"])

    def test_navigation_and_removed_mark(self):
        with pdf.open(self.before) as doc:
            self.mark(doc)
            doc.set_toc([[1, "private-bookmark", 2], [2, "private-child", 2]])
            page = doc[0]
            link = page.get_links()[0]
            link["page"] = 2
            page.update_link(link)
            page = doc[1]
            page.delete_annot(page.first_annot)
            doc.save(self.after)
        r = json.loads(self.cli("--json", code=1))
        self.assertTrue({"bookmarks", "links", "removed"} <= set(r["issues"]))
        self.assertEqual(r["removed"], 1)
        self.assertEqual(r["links_before"], r["links_after"])

    def test_geometry_page_count_and_no_new_marks(self):
        with pdf.open(self.before) as doc:
            doc[2].set_rotation(90)
            doc.new_page()
            doc.save(self.after)
        r = json.loads(self.cli("--json", code=1))
        self.assertTrue({"geometry", "page_count", "no_additions"} <= set(r["issues"]))

    def test_identical_and_invalid_files(self):
        self.after.write_bytes(self.before.read_bytes())
        self.assertEqual(self.cli("--json", code=2), "")
        self.after.write_bytes(b"private-invalid")
        self.assertEqual(self.cli("--json", code=2), "")
        self.after = self.before
        self.assertEqual(self.cli("--json", code=2), "")

    def test_existing_style_changed_on_same_page(self):
        with pdf.open(self.before) as doc:
            page = doc[1]
            old = page.first_annot
            old.set_opacity(0.35)
            old.update()
            page.add_text_annot((100, 100), "private-new")
            doc.save(self.after)
        result = json.loads(self.cli("--pages", "2", "--json", code=1))
        self.assertIn("removed", result["issues"])

    def test_invisible_annotation_and_invalid_range(self):
        with pdf.open(self.before) as doc:
            page = doc[2]
            note = page.add_text_annot((120, 130), "private-note")
            note.set_flags(pdf.PDF_ANNOT_IS_HIDDEN)
            note.update()
            doc.save(self.after)
        r = json.loads(self.cli("--json", code=1))
        self.assertEqual(r["added_pages"], [3])
        self.assertEqual(r["visible_pages"], [])
        self.assertIn("visibility", r["issues"])
        self.assertEqual(self.cli("--pages", "4", "--json", code=2), "")
