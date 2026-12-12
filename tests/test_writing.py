"""Check the portable writing rules and the worked section without private inputs."""

import csv
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools import writing

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools/workflow.py"


class Writing(unittest.TestCase):
    def test_tasks_and_modes(self):
        roles, checks = writing.tables(*writing.sources())
        self.assertEqual(len(roles), 14)
        self.assertEqual(set(checks), {f"{i:02d}" for i in range(1, 32)})
        for name, (numbers, guidance) in roles.items():
            for mode, requirement in (("起草", "候选正文"), ("改稿", "最小修订"), ("复核", "只读")):
                with self.subTest(task=name, mode=mode):
                    prompt = writing.brief(name, mode)
                    self.assertIn(requirement, prompt)
                    self.assertIn(guidance, prompt)
                    self.assertEqual(re.findall(r"^- (\d\d)　", prompt, re.M), numbers)
                    self.assertIn("证据", prompt)
        self.assertEqual(roles["摘要"][0], ["01", "02", "03", "21"])
        self.assertIn("多项条件", writing.brief("结果分析", "复核"))
        self.assertIn("17", roles["本章小结"][0])
        self.assertIn("只作判断标准", writing.brief("系统设计", "复核"))

    def test_reject_missing_rule_and_unlisted_role(self):
        standard, checklist = writing.sources()
        with self.assertRaises(ValueError):
            writing.tables(standard, checklist.replace("| 12 |", "| 13 |"))
        with self.assertRaises(ValueError):
            writing.tables(standard.replace("01 02 03 21", "01 02 03 99"), checklist)
        with self.assertRaises(ValueError):
            writing.brief("unknown", "起草")

    def test_workspace_is_portable(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "工作区"
            subprocess.run([sys.executable, "-X", "utf8", CLI, "init", work],
                           cwd=tmp, check=True, capture_output=True)
            self.assertEqual((work / "AGENTS.md").read_text("utf8"), writing.sources()[0])
            for name in ("README.md", "AGENTS.md", "writing-checklist.md"):
                text = (work / name).read_text("utf8")
                for link in re.findall(r"\]\(([^)\s]+)\)", text):
                    target = (work / link).resolve()
                    self.assertTrue(target.is_relative_to(work.resolve()), link)
                    self.assertTrue(target.is_file(), link)
            checklist = (work / "writing-checklist.md").read_text("utf8")
            self.assertEqual(writing.tables(writing.sources()[0], checklist),
                             writing.tables(*writing.sources()))
            (work / "AGENTS.md").write_text("作者约定", encoding="utf8")
            result = subprocess.run([sys.executable, CLI, "init", work], cwd=tmp, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual((work / "AGENTS.md").read_text("utf8"), "作者约定")

    def test_brief_cli_writes_nothing_in_working_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = [sys.executable, "-B", "-X", "utf8", CLI, "brief"]
            def run(*extra):
                return subprocess.run([*args, *extra], cwd=tmp, text=True, encoding="utf8",
                                      capture_output=True, check=True).stdout
            self.assertIn("方法设计", run())
            self.assertIn("只读", run("章首", "--mode", "复核"))
            self.assertIn("最小修订", run("结果分析", "--mode", "改稿"))
            self.assertIn("候选正文", run("数据与特性"))
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_worked_section_against_raw_examples(self):
        with (ROOT / "examples/parts.csv").open(encoding="utf8", newline="") as src:
            rows = list(csv.DictReader(src))
        self.assertEqual(len(rows), 12)
        prose = (ROOT / "docs/draft-to-section.md").read_text("utf8")
        correct = {}
        for row in rows:
            x, y = int(row["x"]), int(row["y"])
            actual = row["label"] == "合格"
            correct[row["id"]] = ((x >= 5) == actual, (x + y >= 10) == actual)
        for i, method in enumerate(("甲", "乙")):
            errors = [r["label"] for r in rows if not correct[r["id"]][i]]
            n = len(rows) - len(errors)
            line = (f"| {method} | {n} | {errors.count('合格')} | {errors.count('不合格')} | "
                    f"{100*n/len(rows):.2f} |")
            self.assertIn(line, prose)
        self.assertEqual([correct[k] for k in ("P03", "P10", "P06", "P12")],
                         [(False, True), (True, False), (True, True), (False, False)])
        gain = sum(not a and b for a, b in correct.values())
        loss = sum(a and not b for a, b in correct.values())
        self.assertIn(f"纠正规则甲的 {gain} 次误判，同时新增 {loss} 次误判", prose)
        self.assertIn(f"高 {100*(gain-loss)/len(rows):.2f} 个百分点", prose)
