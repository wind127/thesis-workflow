"""Offline numerical claims and scope regressions."""
from contextlib import redirect_stdout, redirect_stderr
from fractions import Fraction
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools import claims


ROOT = Path(__file__).resolve().parents[1]


class ClaimTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "project"
        self.root.mkdir()
        self.source = self.root / "private-source.csv"
        self.report = self.root / "private-text.md"
        self.contract = self.root / "contract.json"
        self.source.write_text("id,组,value\n01,R,0.10\n1,R,0.30\n2,S,0.90\n", encoding="utf-8-sig")
        self.report.write_text("private-note R 均值 20.00%，合计 0.4，样本 2 条。", encoding="utf8")
        fields = {"where": {"组": "R"}, "n": 2, "digits": 2, "scale": 100}
        self.data = dict(
            version=1, csv=self.source.name, key=["id"],
            metrics={
                "avg": dict(fields, op="mean", field="value"),
                "total": dict(fields, op="sum", field="value", scale=1, digits=1),
                "count": dict(fields, op="count", scale=1, digits=0),
            },
            contexts=[dict(file=self.report.name,
                           template="R 均值 [[avg]]%，合计 [[total]]，样本 [[count]] 条。")],
        )

    def run_case(self, expected, raw=None):
        self.contract.write_text(raw or json.dumps(self.data, ensure_ascii=False), encoding="utf8")
        state = {p.name: p.read_bytes() for p in self.root.iterdir()}
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = claims.main([self.contract.name, "--root", str(self.root)])
        self.assertEqual(code, expected)
        self.assertEqual(bool(out.getvalue()), expected == 0)
        self.assertEqual(bool(err.getvalue()), expected != 0)
        self.assertNotIn("private-", out.getvalue() + err.getvalue())
        self.assertNotIn(str(self.root), out.getvalue() + err.getvalue())
        self.assertEqual(state, {p.name: p.read_bytes() for p in self.root.iterdir()})

    def test_public_document_and_csv(self):
        result = subprocess.run(
            [sys.executable, "-B", "-S", "-X", "utf8", "tools/claims.py", "evaluation/claims.json"],
            cwd=ROOT, capture_output=True, encoding="utf8",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("400 行数据，4 个指标，2 处上下文，8 个数字", result.stdout)

    def test_mean_sum_and_count(self):
        self.run_case(0)
        self.assertEqual(claims.render(Fraction("-1.005"), 2), "-1.01")
        self.assertEqual(claims.render(Fraction("0.125"), 2), "0.13")

    def test_context_order_uniqueness_precision_and_missing_value(self):
        text = self.report.read_text(encoding="utf8")
        for bad in (text.replace("R 均值", "S 均值"), text + text.replace("20.00", "99.00"),
                    text.replace("20.00", "20.0"), text.replace("20.00", "120.00"),
                    text.replace("20.00", "19.99") + " A 20.00%", text.replace("20.00", "")):
            self.report.write_text(bad, encoding="utf8")
            self.run_case(1)

    def test_empty_selection_denominator_and_unknown_operation(self):
        rule = self.data["metrics"]["avg"]
        for key, value in [("where", {"组": "X"}), ("n", 3), ("n", True), ("field", "missing"),
                           ("op", "sum(value) / 2"), ("scale", 1000), ("digits", -1)]:
            old = rule[key]
            rule[key] = value
            self.run_case(1)
            rule[key] = old

    def test_duplicate_headers_records_json_and_nonfinite_values(self):
        csv = self.source.read_text(encoding="utf-8-sig")
        self.run_case(1, '{"version":1,' + json.dumps(self.data)[1:])
        for bad in [csv + "1,S,0.27\n", csv.replace("id,组", "id,id"), "id,组,value\n",
                    *(csv.replace("0.10", value) for value in ("NaN", "inf", "-Infinity", ""))]:
            self.source.write_text(bad, encoding="utf8")
            self.run_case(1)

    def test_paths_stay_in_root(self):
        (self.base / "private-source.csv").write_bytes(self.source.read_bytes())
        for path in ("../private-source.csv", str(self.source), "sub/../private-source.csv"):
            self.data["csv"] = path
            self.run_case(2)
        self.data["csv"] = self.source.name
        self.data["contexts"][0]["file"] = self.source.name
        self.run_case(1)
