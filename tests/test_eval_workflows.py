"""Independent CLI regression cases with synthetic prompts only."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from evaluation import workflows


ROOT = Path(__file__).resolve().parents[1]


class WorkflowEvaluationTests(unittest.TestCase):
    def cli(self, name, *args):
        return subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(ROOT / "tools" / name), *args],
            capture_output=True, encoding="utf8",
        )

    def test_ambiguous_ids_before_filtering(self):
        sample = str(ROOT / "examples" / "paragraphs.csv")
        for option, value in [("--role", "结果"), ("--section", "1.1")]:
            with self.subTest(option=option):
                p = self.cli("paragraphs.py", sample, "--id", "P03", option, value)
                self.assertEqual(p.returncode, 2)
                self.assertIn("--doc", p.stderr)
                self.assertEqual(p.stdout, "")
        ok = self.cli("paragraphs.py", sample, "--id", "P03", "--doc", "D1", "--role", "结果")
        self.assertEqual(ok.returncode, 0)
        self.assertIn("D1/P03", ok.stdout)

    def test_pdf_parse_errors_do_not_echo_arguments(self):
        for options in [("--min-font", "private-test.pdf"), ("private-test.pdf",)]:
            with self.subTest(options=options):
                p = self.cli("pdf_audit.py", "input.pdf", *options)
                self.assertEqual(p.returncode, 2)
                self.assertEqual(p.stdout, "")
                self.assertNotIn("private-test", p.stderr)
                self.assertIn("pdf_audit.py", p.stderr)

    def test_crash_or_wrong_rejection_does_not_count_as_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            for message in ("Traceback (most recent call last)\nID 重复", "其他错误"):
                output = subprocess.CompletedProcess([], 1, "", message)
                with patch.object(subprocess, "run", return_value=output):
                    with self.assertRaises(workflows._Failure):
                        workflows._run(ROOT, Path(tmp), "workflow", "compare",
                                       code=1, message="ID 重复")

    def test_failed_suite_keeps_paths_and_data_out_of_results(self):
        with patch.object(subprocess, "run", side_effect=OSError(workflows.CANARY)):
            rows = workflows.evaluate(ROOT)
        self.assertGreater(len(rows), 0)
        self.assertEqual(len(rows), len({r["id"] for r in rows}))
        self.assertEqual({r["kind"] for r in rows}, {"clean", "fault"})
        self.assertFalse(any(r["passed"] for r in rows))
        self.assertNotIn(workflows.CANARY, str(rows))
        self.assertNotIn(str(ROOT), str(rows))
