"""以独立临时目录模拟本地论文工作区。"""
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import snapshot

TOOL = Path(snapshot.__file__).resolve()


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.root = self.base / "paper"
        self.root.mkdir()
        (self.root / "记录").mkdir()
        self.record = "记录/初版.json"
        self.name = "图 1.csv"
        self.file = self.root / self.name
        self.file.write_bytes(b"v1\n")
        self.private = self.base / "private"
        self.private.mkdir()
        self.external = self.private / "other.csv"
        self.external.write_bytes(b"v1\n")
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.root)

    def cli(self, *args, status=0):
        err = io.StringIO()
        with patch.object(sys, "argv", [str(TOOL), *args]), redirect_stderr(err), redirect_stdout(io.StringIO()):
            try:
                actual = snapshot.main()
            except SystemExit as exc:
                actual = exc.code
        self.assertEqual(actual, status, (args, err.getvalue()))
        return err.getvalue()

    def row(self, **changes):
        return dict({"path": self.name, "size": 3,
                     "sha256": hashlib.sha256(self.file.read_bytes()).hexdigest()}, **changes)

    def bad_manifest(self, text):
        (self.root / self.record).write_text(text, encoding="utf-8")
        self.cli("check", self.record, status=1)

    def test_save_and_check_selected_files(self):
        (self.root / "记录" / "empty.txt").touch()
        subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(TOOL), "save",
                        self.record, "./" + self.name, os.path.join("记录", "empty.txt")],
                       capture_output=True, check=True)
        data = json.loads((self.root / self.record).read_text(encoding="utf-8"))
        self.assertEqual(data, {"version": 1, "files": [
            self.row(), {"path": "记录/empty.txt", "size": 0,
                         "sha256": hashlib.sha256(b"").hexdigest()},
        ]})
        (self.root / "new.tex").touch()
        self.cli("check", self.record)
        self.file.write_bytes(b"v2\n")
        err = self.cli("check", self.record, status=1)
        self.assertIn(self.name, err)
        self.file.rename(self.root / "renamed.csv")
        self.cli("check", self.record, status=1)

    def test_exclusive_and_nonempty(self):
        self.cli("save", self.record, status=2)
        for files in [(self.name, self.name), (self.name, "./" + self.name),
                      (self.name, self.record), ("记录",), ("missing",)]:
            with self.subTest(files=files):
                self.cli("save", self.record, *files, status=1)
                self.assertFalse((self.root / self.record).exists())
        self.cli("save", self.record, self.name)
        content = (self.root / self.record).read_bytes()
        self.file.write_bytes(b"new")
        self.cli("save", self.record, self.name, status=1)
        self.assertEqual((self.root / self.record).read_bytes(), content)

    def test_invalid_structure_types_and_duplicate_keys(self):
        for content in ["", "[", "[]", '{"version":1,"files":[]}',
                        '{"version":true,"files":[]}', '{"version":1,"files":[{},{}]}',
                        '{"version":2,"files":[]}', '{"version":1,"files":{}}',
                        '{"version":1,"files":[],"files":[' + json.dumps(self.row()) + ']}']:
            with self.subTest(content=content):
                self.bad_manifest(content)
        for rows in [[self.row(), self.row()], [self.row(size=True)], [self.row(size=-1)],
                     [self.row(path=None)], [self.row(extra=0)], [self.row(sha256="bad")],
                     [self.row(path=self.record)], [self.row(size=7)]]:
            with self.subTest(rows=rows):
                self.bad_manifest(json.dumps({"version": 1, "files": rows}))

    def test_no_escape_for_files_or_manifest(self):
        names = ("../private/other.csv", "记录/../../private/other.csv", str(self.external),
                 "C:/other.csv", r"\\host\file", "NUL.txt", "x:secret", "x.", "")
        for index, name in enumerate(names):
            with self.subTest(name=name):
                self.record = f"记录/检查-{index}.json"
                self.cli("save", self.record, name, status=1)
                self.assertFalse((self.root / self.record).exists())
                self.bad_manifest(json.dumps({"version": 1, "files": [self.row(path=name)]}))
        self.cli("save", "../escape.json", self.name, status=1)
        self.assertFalse((self.base / "escape.json").exists())
        self.cli("check", "../private/other.csv", status=1)

    def test_hardlink_rejected(self):
        try:
            os.link(self.external, self.root / "alias")
        except OSError as exc:
            self.skipTest(str(exc))
        self.cli("save", self.record, "alias", status=1)
        self.bad_manifest(json.dumps({"version": 1, "files": [self.row(path="alias")]}))

    def assert_outside_rejected(self):
        self.cli("save", self.record, "outside/other.csv", status=1)
        self.cli("save", "outside/escape.json", self.name, status=1)
        self.assertFalse((self.private / "escape.json").exists())
        self.bad_manifest(json.dumps({"version": 1, "files": [self.row(path="outside/other.csv")]}))

    @unittest.skipUnless(os.name == "nt", "Windows 专有的目录联接点")
    def test_junction_rejected(self):
        import _winapi
        if not hasattr(_winapi, "CreateJunction"):
            self.skipTest("当前 Python 无法创建测试用联接点")
        _winapi.CreateJunction(str(self.private), str(self.root / "outside"))
        self.assert_outside_rejected()

    def test_symlink_rejected(self):
        try:
            (self.root / "outside").symlink_to(self.private, target_is_directory=True)
            (self.root / "alias").symlink_to(self.external)
        except OSError as exc:
            self.skipTest(f"无法在此环境创建符号链接，错误码 {exc.errno}")
        self.cli("save", self.record, "alias", status=1)
        self.assert_outside_rejected()
        self.bad_manifest(json.dumps({"version": 1, "files": [self.row(path="alias")]}))


if __name__ == "__main__":
    unittest.main()
