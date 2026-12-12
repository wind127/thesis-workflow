"""用最小合成 XML 部件核对盘点逻辑，不需要 Office 或真实论文插图。"""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from tools import pptx_audit


BASE = "http://schemas.openxmlformats.org/"
NS = (f'xmlns:p="{BASE}presentationml/2006/main" xmlns:a="{BASE}drawingml/2006/main" '
      f'xmlns:r="{BASE}officeDocument/2006/relationships" xmlns:v="urn:test"')
API = BASE + "officeDocument/2006/relationships/"
TEXT = "<p:txBody><a:p><a:r><a:t>private-label</a:t></a:r></a:p></p:txBody>"
FILL = '<p:blipFill><a:blip r:embed="img"/></p:blipFill>'


def picture(x=0, w=100, rot=0, fill=FILL):
    return (f'<p:pic>{fill}<p:spPr><a:xfrm rot="{rot}"><a:off x="{x}" y="0"/>'
            f'<a:ext cx="{w}" cy="80"/></a:xfrm></p:spPr></p:pic>')


def relations(rows):
    return f'<Relationships xmlns="{BASE}package/2006/relationships">' + "".join(
        f'<Relationship Id="{key}" Type="{API}{kind}" Target="{target}" TargetMode="{mode}"/>'
        for key, kind, target, mode in rows) + "</Relationships>"


class SlidesTest(unittest.TestCase):
    def test_argument_error_does_not_echo_paths(self):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out), self.assertRaises(SystemExit):
            pptx_audit.main(["private-first", "private-path.pptx"])
        self.assertNotIn("private-", out.getvalue())

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "private-file.pptx"

    def build(self, slides, external=False, bad_slide=False):
        entries = []
        links = []
        with ZipFile(self.path, "w") as z:
            for i, content in enumerate(slides):
                # 页面顺序、关系表顺序、文件名顺序故意不同。
                page = f"slides/slide{len(slides)-i}.xml"
                entries.append(f'<p:sldId id="{256+i}" r:id="ref{i}"/>')
                links.insert(0, (f"ref{i}", "slide", "missing.xml" if bad_slide else page, "Internal"))
                z.writestr(f"ppt/{page}", f'<p:sld {NS}><p:cSld><p:spTree>{content}'
                           '</p:spTree></p:cSld></p:sld>')
                modes = [("img", "image", "../media/private.png", "Internal"),
                         ("svg", "image", "../media/private.svg", "Internal")]
                if external:
                    modes[0] = ("img", "image", "https://example.org/private", "External")
                z.writestr(f"ppt/slides/_rels/{Path(page).name}.rels", relations(modes))
            z.writestr("ppt/presentation.xml", f'<p:presentation {NS}><p:sldIdLst>'
                       + "".join(entries) + '</p:sldIdLst><p:sldSz cx="100" cy="80"/></p:presentation>')
            z.writestr("ppt/_rels/presentation.xml.rels", relations(links))
            z.writestr("ppt/media/private.png", b"mock")
            z.writestr("ppt/media/private.svg", b"mock")

    def test_order_native_objects_and_read_only(self):
        self.build([picture(), f"<p:grpSp><p:sp>{TEXT}</p:sp><p:cxnSp/></p:grpSp>"
                    "<p:graphicFrame><a:graphic><a:tbl/></a:graphic></p:graphicFrame>"
                    "<p:graphicFrame><a:graphic><v:chart/></a:graphic></p:graphicFrame>"])
        original = self.path.read_bytes()
        output = io.StringIO()
        with redirect_stdout(output):
            pptx_audit.main([str(self.path), "--json"])
        self.assertNotIn("private", output.getvalue())
        report = json.loads(output.getvalue())
        self.assertEqual(report["flagged_pages"], 1)
        first, second = report["pages"]
        self.assertEqual(first["max_bitmap_pct"], 100)
        self.assertIn("single_full_picture", first["flags"])
        for key in ("shapes", "text_objects", "groups", "connectors", "charts", "tables"):
            self.assertEqual(second[key], 1, key)
        self.assertEqual(second["flags"], [])
        self.assertEqual(original, self.path.read_bytes())

    def test_clipping_rotation_and_nested_group(self):
        self.build([picture(-30) + "<p:sp/>", picture(31), picture(rot=5400000),
                    "<p:grpSp><p:grpSp>" + picture() + "</p:grpSp></p:grpSp>"])
        big, small, rotated, nested = pptx_audit.audit(self.path)["pages"]
        self.assertEqual(big["max_bitmap_pct"], 70)
        self.assertEqual(big["flags"], ["large_bitmap"])
        self.assertEqual(small["max_bitmap_pct"], 69)
        self.assertEqual(small["flags"], [])
        for p in (rotated, nested):
            self.assertIsNone(p["max_picture_pct"])
            self.assertEqual(p["flags"], ["unmeasured"])

    def test_svg_fallback_and_shape_fill(self):
        svg = '<p:blipFill><a:blip r:embed="img"><v:svgBlip r:embed="svg"/></a:blip></p:blipFill>'
        self.build([picture(fill=svg), picture(fill="").replace("p:pic", "p:sp").replace(
            "</p:spPr>", FILL.replace("p:blipFill", "a:blipFill") + "</p:spPr>")])
        vector, shape = pptx_audit.audit(self.path)["pages"]
        self.assertIsNone(vector["max_bitmap_pct"])
        self.assertIn("large_picture", vector["flags"])
        self.assertEqual(shape["picture_fills"], 1)
        self.assertEqual(shape["pictures"], 0)
        self.assertIn("large_bitmap", shape["flags"])

    def test_external_image_and_private_summary(self):
        self.build([picture() + f"<p:sp>{TEXT}</p:sp>"], external=True)
        page = pptx_audit.audit(self.path)["pages"][0]
        self.assertIn("unknown_image", page["flags"])
        self.assertNotIn("single_full_picture", page["flags"])
        out = io.StringIO()
        with redirect_stdout(out):
            pptx_audit.main([str(self.path)])
        self.assertNotIn("private", out.getvalue())
        self.assertIn("第 1 页", out.getvalue())

    def test_broken_slide_reference_does_not_reveal_path(self):
        self.build([picture()], bad_slide=True)
        err = io.StringIO()
        with redirect_stderr(err), self.assertRaises(SystemExit) as result:
            pptx_audit.main([str(self.path)])
        self.assertEqual(result.exception.code, 2)
        self.assertNotIn("private", err.getvalue())
        self.assertNotIn("missing.xml", err.getvalue())
