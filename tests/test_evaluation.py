"""Coverage of the gates themselves. No downloads, model or XeLaTeX required."""
import json
from importlib.util import find_spec
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools import evaluate

ROOT = Path(__file__).resolve().parents[1]
SHOW = ROOT/"study/showcase"


class AssessmentTest(unittest.TestCase):
    def test_changed_and_unaligned_ids(self):
        a = [dict(id="a",kind="clean",passed=True),dict(id="b",kind="fault",passed=False)]
        b = [a[0],dict(a[1],passed=True)]
        self.assertEqual(evaluate.assessment(a,b)["changed"],["b"])
        with self.assertRaises(ValueError):
            evaluate.assessment(a,b[::-1])
        with self.assertRaises(ValueError):
            evaluate.assessment([],[])

    def test_missing_group(self):
        with self.assertRaises(ValueError):
            evaluate.counts([dict(id="a",kind="clean",passed=True)])

    def test_json_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/"private-name.json"
            dest.write_text("old",encoding="utf8")
            result = subprocess.run([sys.executable,str(ROOT/"tools/evaluate.py"),"release",
                                     "--json",str(dest)], capture_output=True)
            self.assertEqual(result.returncode,2)
            self.assertNotIn(b"private-name",result.stderr)
            self.assertEqual(dest.read_text(encoding="utf8"),"old")


@unittest.skipUnless(find_spec("pymupdf") and find_spec("numpy"),"安装 study/requirements.txt 后评测成稿")
class PublishedTest(unittest.TestCase):
    def test_published_assets(self):
        # Works in a clean clone with no reference run.
        issues = {k:v for k,v in evaluate.release().items() if v}
        self.assertEqual(issues,{})

    def test_sample_registry(self):
        from evaluation.cases import CASES
        stored = json.loads((ROOT/"evaluation/baseline/study.json").read_text("utf8"))
        self.assertEqual([t[:3] for t in CASES],[(r["id"],r["component"],r["kind"]) for r in stored])
        self.assertEqual(set(evaluate.TARGETS),{n for n,_,kind,_ in CASES if kind=="fault"})

    def test_vector_position_change(self):
        import zipfile
        from evaluation import artifacts, cases
        import pymupdf as pdf
        source = artifacts.load(SHOW/"scores.json")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"gen").mkdir()
            figure = root/"gen/accuracy.pdf"
            with zipfile.ZipFile(SHOW/"latex-source.zip") as z:
                figure.write_bytes(z.read("gen/accuracy.pdf"))
            with pdf.open(figure) as doc:
                labels = doc[0].get_text()
                self.assertLess(artifacts.curve_error(doc[0], source), .02)
            cases.mutate(root,"plot")
            with pdf.open(figure) as doc:
                self.assertEqual(doc[0].get_text(),labels)
                self.assertGreater(artifacts.curve_error(doc[0], source),1)
