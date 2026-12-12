"""Cross-project launcher tests. Fixture scripts live in a clean synthetic repository."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ProjectTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.rep = Path(temp.name).resolve() / "repo"
        self.out = self.rep.parent / "测量 & audit"
        (self.rep / "tools").mkdir(parents=True)
        for item in ["project.py", "snapshot.py"]:
            shutil.copyfile(ROOT / "tools" / item, self.rep / "tools" / item)
        self.config = self.rep / "case.json"

    def stage(self, name, code, outputs, **extra):
        (self.rep / f"{name}.py").write_text(
            "from pathlib import Path\nimport sys\nout = Path(sys.argv[1])\n" + code, "utf8")
        return {"name": name, "script": name+".py", "outputs": outputs, **extra}

    def save(self, *stages):
        self.config.write_text(json.dumps({"version": 1, "stages": stages}), "utf8")

    def launch(self, *, resume=False, ok=True):
        process = subprocess.run(
            [sys.executable, "-X", "utf8", self.rep / "tools/project.py", self.config,
             self.out] + (["--resume"] if resume else []),
            cwd=self.rep.parent, encoding="utf8", capture_output=True)
        self.assertEqual(process.returncode, 0 if ok else 1, process.stdout + process.stderr)
        self.assertNotIn("Traceback", process.stderr)
        return process.stdout

    def done(self):
        return json.loads((self.out / ".project.json").read_text("utf8"))["done"]

    def test_real_numeric_project_and_modified_output(self):
        shutil.copytree(ROOT / "examples/mini-study", self.rep / "examples/mini-study")
        self.config = self.rep / "examples/mini-study/project.json"
        self.assertIn("8 次积分", self.launch())
        report = self.out / "report.md"
        self.assertIn("| 24 | +30.003472 | -30.001736 |", report.read_text("utf8"))
        self.launch(ok=False)
        stdout = self.launch(resume=True)
        self.assertEqual(stdout.count("跳过"), 2)
        self.assertIn("8 次积分", stdout)
        self.assertEqual([x["name"] for x in self.done()], ["integrate", "report", "audit"])
        report.write_bytes(b"edited")
        self.launch(resume=True, ok=False)
        self.assertEqual(report.read_bytes(), b"edited")

    def test_failed_stage_can_be_repaired_then_resume(self):
        first = self.stage("first", "(out/'result').open('x').close()", ["result"])
        last = self.stage("last", "sys.exit(11)", [])
        self.save(first, last)
        self.launch(ok=False)
        self.assertEqual([x["name"] for x in self.done()], ["first"])
        self.stage("last", "print('fixed')", [])
        self.assertIn("fixed", self.launch(resume=True))
        self.assertEqual(len(self.done()), 2)
        self.stage("first", "sys.exit(12)", ["result"])
        self.assertNotIn("运行", self.launch(resume=True, ok=False))

    def test_reject_bad_cache_added_input_and_changed_config(self):
        assets = {"x": ["https://example.com/example", hashlib.sha256(b"xyz").hexdigest()]}
        (self.rep / "manifest.json").write_text(json.dumps(assets), "utf8")
        (self.rep / "docs").mkdir()
        (self.rep / "docs/a.tex").write_bytes(b"abc")
        stage = self.stage("prepare", "Path('data').mkdir()\nPath('data/x').write_bytes(b'xyz')\n"
                           "(out/'ok').write_bytes(b'1')", ["ok"], inputs=["docs/*.tex"],
                           cache={"dir": "data", "manifest": "manifest.json"})
        self.save(stage)
        self.launch()
        self.launch(resume=True)
        (self.rep / "data/x").write_bytes(b"wrong")
        self.launch(resume=True, ok=False)
        (self.rep / "data/x").write_bytes(b"xyz")
        (self.rep / "docs/b.tex").write_bytes(b"new chapter")
        self.launch(resume=True, ok=False)
        self.save(dict(stage, inputs=["docs/a.tex"]))
        self.launch(resume=True, ok=False)

    def test_fail_on_overwritten_upstream_result(self):
        first = self.stage("first", "(out/'result').write_bytes(b'ok')", ["result"])
        last = self.stage("last", "(out/'result').write_bytes(b'changed')", [])
        self.save(first, last)
        self.launch(ok=False)
        self.assertEqual(len(self.done()), 1)
        self.launch(resume=True, ok=False)

    def test_script_traversal_and_unknown_fields(self):
        for stage in ({"script": "../offsite.py"}, {"script": "nested/../cmd.py"},
                      {"script": "bad.bat"}, {"command": "shell"}, {"outputs": ["../unsafe"]},
                      {"outputs": [".PROJECT.JSON"]}):
            with self.subTest(stage=stage):
                self.save({"name": "run", "script": "a.py", "outputs": [], **stage})
                self.launch(ok=False)
                self.assertFalse(self.out.exists())

    def test_missing_declared_output(self):
        self.save(self.stage("missing", "pass", ["report.md"]))
        self.launch(ok=False)
        self.assertEqual(self.done(), [])
