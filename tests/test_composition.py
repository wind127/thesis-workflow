"""Structural checks do not score prose or verify the cited sources."""
import json
from pathlib import Path
import unittest

from tools.composition import audit

ROOT = Path(__file__).resolve().parents[1]


class CompositionTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "evaluation/writing/section.json").read_text("utf8"))
        self.plan, self.actual = self.data["plan"], self.data["actual"]

    def test_example_matches_manuscript(self):
        text = (ROOT / "editions/vision/manuscript/results.tex").read_text("utf8")
        section = text.split(r"\subsection{" + self.plan["title"] + "}")[1]
        blocks = section.split(r"\subsection{")[0].strip().split("\n\n")
        self.assertEqual(len(blocks), 4)
        self.assertTrue(blocks[1].startswith(r"\vplot{gains}"))
        for i in (0, 2, 3):
            self.assertEqual(self.actual[i]["text"], blocks[i])
        self.assertEqual(audit(self.data)[0]["written"], 421)

    def test_nested_sections_count_text_once(self):
        parent = dict(self.plan, id="5", direct=[10, 20], items=[
            dict(self.plan["items"][0], id="lead"),
            dict(self.plan, id="5.5", direct=[0, 0], items=[self.plan])])
        self.data["plan"] = parent
        self.actual.insert(0, dict(self.actual[0], id="lead", text="甲、乙 F1 3.5%"))
        leaf, middle, top = audit(self.data)
        self.assertEqual([r["written"] for r in (leaf, middle, top)], [421, 0, 2])
        self.assertEqual([r["subtotal"] for r in (leaf, middle, top)], [421, 421, 423])
        self.assertEqual(top["total"], [310, 470])

    def test_plan_only_does_not_fabricate_counts(self):
        row = audit({"plan": self.plan}, plan_only=True)[0]
        self.assertIsNone(row["written"])
        self.assertIsNone(row["subtotal"])
        with self.assertRaisesRegex(ValueError, "actual"):
            audit({"plan": self.plan})

    def test_broken_reading_order(self):
        self.plan["items"][1]["after"] = "P1"
        with self.assertRaisesRegex(ValueError, "fig:gains"):
            audit(self.data)
        self.plan["items"][1]["after"] = "P2"
        self.actual.reverse()
        with self.assertRaisesRegex(ValueError, "P1"):
            audit(self.data)

    def test_missing_or_ambiguous_information(self):
        for item, field, replacement in [
            (self.plan, "direct", [9, 1]), (self.plan["items"][0], "given", ""),
            (self.plan["items"][3], "id", "P1"), (self.actual[1], "number", None),
            (self.actual[2], "page", True), (self.actual[3], "evidence", " ")]:
            with self.subTest(field=field):
                old = item[field]
                item[field] = replacement
                with self.assertRaisesRegex(ValueError, field if field != "id" else "重复"):
                    audit(self.data)
                item[field] = old
        self.actual.pop()
        with self.assertRaisesRegex(ValueError, "P3"):
            audit(self.data)
