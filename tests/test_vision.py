"""Small, offline checks. The full independently sealed replay lives in evaluation/vision/."""
from hashlib import sha256
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from vision import fetch

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT/"evaluation/vision"
DATA = ROOT/"vision/showcase"


class Downloads(unittest.TestCase):
    url = "https://example.invalid/asset"
    payload = b"abcdefgh"
    expected = sha256(payload).hexdigest()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.target = Path(folder.name) / "asset.bin"
        self.partial = self.target.with_suffix(".bin.download")
        request = patch.object(fetch, "urlopen")
        self.urlopen = request.start()
        self.addCleanup(request.stop)
        timer = patch.object(fetch, "time")
        timer.start()
        self.addCleanup(timer.stop)

    @staticmethod
    def response(data, status=200, headers=None):
        stream = BytesIO(data)
        stream.status = status
        stream.headers = headers or {}
        return stream

    def ranges(self):
        return [call.args[0].get_header("Range") for call in self.urlopen.call_args_list]

    def test_restart_after_unsatisfiable_range(self):
        self.partial.write_bytes(b"obsolete")

        def serve(request, timeout):
            self.assertEqual(self.partial.read_bytes(), b"obsolete")
            if self.urlopen.call_count == 1:
                raise HTTPError(self.url, 416, "Range Not Satisfiable", {}, None)
            if self.urlopen.call_count == 2:
                raise OSError("temporary disconnect")
            return self.response(self.payload)

        self.urlopen.side_effect = serve
        fetch.fetch(self.url, self.target, self.expected)
        self.assertEqual(self.ranges(), ["bytes=8-", None, None])
        self.assertEqual(self.target.read_bytes(), self.payload)
        self.assertFalse(self.partial.exists())

    def test_repeated_416_is_bounded(self):
        self.partial.write_bytes(b"obsolete")
        self.urlopen.side_effect = HTTPError(self.url, 416, "Range Not Satisfiable", {}, None)
        with self.assertRaises(HTTPError):
            fetch.fetch(self.url, self.target, self.expected)
        self.assertEqual(self.ranges(), ["bytes=8-"] + [None] * 5)
        self.assertEqual(self.partial.read_bytes(), b"obsolete")
        self.assertFalse(self.target.exists())

    def test_existing_asset_mismatch_is_preserved(self):
        self.target.write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "Existing file"):
            fetch.fetch(self.url, self.target, self.expected)
        self.urlopen.assert_not_called()
        self.assertEqual(self.target.read_bytes(), b"other")

    def test_resume_valid_range(self):
        self.partial.write_bytes(self.payload[:3])
        self.urlopen.return_value = self.response(
            self.payload[3:], 206, {"Content-Range": "bytes 3-7/8"})
        fetch.fetch(self.url, self.target, self.expected)
        self.assertEqual(self.ranges(), ["bytes=3-"])
        self.assertEqual(self.target.read_bytes(), self.payload)


class Protocol(unittest.TestCase):
    def test_two_passes(self):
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
