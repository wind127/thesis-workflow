import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "workflow.py"


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)

    def cli(self, *args, ok=True):
        r = subprocess.run([sys.executable, "-X", "utf8", str(CLI), *args],
                           cwd=self.path, capture_output=True, encoding="utf8")
        self.assertEqual(r.returncode, 0 if ok else 1, r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_deeply_nested_manifest_is_a_clean_verification_error(self):
        (self.path / "manifest.json").write_bytes(b"[" * 2000 + b"]" * 2000)
        self.cli("verify", ".", ok=False)

    def test_demo(self):
        self.cli("demo", "演示")
        self.cli("verify", "演示")
        dest = self.path / "演示"
        s = json.loads((dest / "counts.json").read_text("utf8"))
        self.assertEqual(s, {"groups": {"a": 6, "b": 2, "c": 3, "d": 1},
                             "n": 12, "correct_A": 8, "correct_B": 9})
        self.assertIn("+8.33", (dest / "report.md").read_text("utf8"))
        ElementTree.parse(dest / "figure.svg")
        for p in dest.iterdir():
            self.assertEqual(p.read_bytes(), (ROOT / "examples" / "report" / p.name).read_bytes())
        self.cli("demo", "演示", ok=False)
        (dest / "figure.svg").write_text("<svg/>", encoding="utf8")
        self.cli("verify", "演示", ok=False)

    def test_init_preserves_notes(self):
        self.cli("init", "work")
        plan = self.path / "work" / "plan.md"
        self.assertTrue(plan.is_file())
        for name in ("handoff.md", "figure-handoff.md", "revision-decisions.md"):
            with self.subTest(name=name):
                self.assertEqual((self.path / "work" / name).read_bytes(),
                                 (ROOT / "templates" / name).read_bytes())
        plan.write_bytes(b"my notes")
        self.cli("init", "work", ok=False)
        self.assertEqual(plan.read_bytes(), b"my notes")

    def compare(self, b, ok=True):
        (self.path / "t").write_bytes(b"\xef\xbb\xbfid,label\r\n01,x\r\n02,y\r\n")
        (self.path / "a").write_bytes(b"id,prediction\n02,y\n01,x\n")
        (self.path / "b").write_text("id,prediction\n" + b, encoding="utf8")
        self.cli("compare", "t", "a", "b", "out", ok=ok)

    def test_pair_by_id_and_negative_change(self):
        self.compare("01,y\n02,y\n")
        self.cli("verify", "out")
        report = self.path / "out" / "report.md"
        self.assertIn("-50.00", report.read_text("utf8"))

    def test_tied(self):
        self.compare("01,x\n02,y\n")
        self.cli("verify", "out")
        self.assertIn("+0.00", (self.path / "out" / "report.md").read_text("utf8"))

    def test_invalid_members(self):
        for invalid in ["", "01,x\n01,y", "01,x", "01,x\n03,y", "01,x\n02,",
                        "01, x\n02,y", "01,x,z\n02,y"]:
            with self.subTest(data=invalid):
                self.compare(invalid, ok=False)
                self.assertFalse((self.path / "out").exists())

    def test_broken_manifest(self):
        self.cli("demo", "case")
        (self.path / "case" / "manifest.json").write_bytes(b"[]")
        self.cli("verify", "case", ok=False)
