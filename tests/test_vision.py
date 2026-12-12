"""Small, offline checks. The full independently sealed replay lives in evaluation/vision/."""
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT/"evaluation/vision"
DATA = ROOT/"vision/showcase"


class Protocol(unittest.TestCase):
    def test_two_passes(self):
        from hashlib import sha256
        def digest(p):
            return sha256(p.read_bytes()).hexdigest()
        before, after = [json.loads((SUITE/(name+".json")).read_text("utf8"))
                         for name in ("before","after")]
        self.assertEqual(before["inputs"],after["inputs"])
        self.assertEqual(before["audit_sha256"],digest(SUITE/"frozen_audit.py"))
        self.assertEqual(after["audit_sha256"],digest(ROOT/"vision/audit.py"))
        for run,detected in ((before,17),(after,18)):
            self.assertEqual(run["suite_sha256"],digest(SUITE/"holdout.py"))
            self.assertEqual(run["invalid"],0)
            self.assertEqual({r["id"] for r in run["cases"] if not r["ok"]},
                             {"H16"} if detected==17 else set())
            self.assertEqual(run["reject"],{"correct":detected,"total":18})
            self.assertEqual(run["pass"],{"correct":5,"total":5})


@unittest.skipUnless(all(importlib.util.find_spec(k) for k in ("pymupdf","numpy")),
                     "optional offline study dependencies")
class Manuscript(unittest.TestCase):
    def test_page_roles(self):
        import pymupdf
        from vision.audit import audit
        for page_no,title in [(1,"摘要"),(2,"Abstract")]:
            for role in ("header","heading"):
                with self.subTest(page=page_no, role=role), tempfile.TemporaryDirectory() as d:
                    d = Path(d)
                    for f in ["C10.npz","C100.npz","metrics.csv","summary.tex","main.tex"]:
                        shutil.copyfile(DATA/f,d/f)
                    with pymupdf.open(DATA/"main.pdf") as doc:
                        pg = doc[page_no]
                        for box in pg.get_text("blocks"):
                            if "".join(box[4].split()).startswith(title) and (
                                (role=="header" and box[1]<85) or
                                (role=="heading" and 95<box[1]<150)):
                                pg.add_redact_annot(pymupdf.Rect(box[:4]),fill=False)
                        pg.apply_redactions(images=0,graphics=0)
                        doc.save(d/"main.pdf")
                    with self.assertRaisesRegex(ValueError,"abstract (chapter heading|running header)"):
                        audit(d)

    def test_clean(self):
        from vision.audit import audit
        audit(DATA)
