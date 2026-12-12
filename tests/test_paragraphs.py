import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "paragraphs.py"
EXAMPLE = ROOT / "examples" / "paragraphs.csv"


class ParagraphTests(unittest.TestCase):
    def cli(self, *args, ok=True, path=EXAMPLE):
        proc = subprocess.run([sys.executable, "-X", "utf8", str(CLI), str(path), *args],
                              capture_output=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0 if ok else 2, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertNotIn("private-path", proc.stderr + proc.stdout)
        return proc.stdout

    def test_context(self):
        out = self.cli("--doc", "D1", "--id", "P03", "--role", "结果", "--context", "1")
        self.assertIn("D1/P02", out)
        self.assertIn("D1/P04", out)
        self.assertNotIn("D1/P05", out)
        self.assertNotIn("D2/", out)
        out = self.cli("--doc", "D1", "--id", "P05", "--context", "1")
        self.assertNotIn("D2/", out)

    def test_stats(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "index.csv"
            path.write_text("doc,id,section,page,role,text\n"
                            "D,a,1,1,R,甲的结果（6%）。\n"
                            "D,b,1,1,R,乙B，8 mm。\n", encoding="utf-8-sig")
            out = self.cli("--stats", path=path)
            self.assertIn("D\tR\t2\t5\t1\t2.5\t4\t4,1", out)
            self.assertNotIn("甲", out)

    def test_ambiguity_and_selectors(self):
        self.cli("--id", "P01", ok=False)
        self.cli("--role", "缺项", ok=False)
        self.cli("--context", "1", ok=False)
        self.assertEqual(len(self.cli("--section", "1.1", "--role", "结果").splitlines()), 2)
        self.assertIn("…", self.cli("--doc", "D2"))

    def test_empty_filter_never_discloses_notes(self):
        for option in ("--doc", "--section", "--role", "--id"):
            for value in ("", "  "):
                self.assertEqual(self.cli(option, value, ok=False), "")
        self.cli("private-path.csv", ok=False)

    def test_bad_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "index.csv"
            for row in ["D,a,2,3,R,乙", "D,b,2,1,R,乙", "D,b,2,0,R,乙",
                        "D,b,2,2,R,", "D,b,2,2,R,乙,字"]:
                path.write_text("doc,id,section,page,role,text\nD,a,1,2,R,甲\n" + row,
                                encoding="utf-8")
                self.cli(ok=False, path=path)
