"""Regression checks for the writing experiment. No model calls."""
from pathlib import Path
import tempfile
import unittest

from evaluation.writing import probe, score, reading
from tools import writing


class WritingExperiment(unittest.TestCase):
    def test_balanced_blinding(self):
        for key in score.IDS:
            a, b = (score.positions(reader,key) for reader in score.READERS)
            self.assertEqual(a["L"], b["R"])
            self.assertEqual(set(a.values()), set(score.VERSIONS))
        self.assertEqual(sum(score.positions("j1",k)["L"]=="after" for k in score.IDS),7)

    def test_scores_and_boundaries(self):
        trial = {"scores":[2,1,2,1,2],"note":"核对限定","fatal":False}
        self.assertTrue(score.validate(trial)["ok"])
        for changes in ({"fatal":True}, {"scores":[2,2,0,2,2]}, {"scores":[1,2,2,2,2]}):
            self.assertFalse(score.validate(dict(trial,**changes))["ok"])
        for changes in ({"note":" "},{"scores":[2,2,2,2,3]},{"scores":[True,2,2,2,2]},
                        {"fatal":"false"},{"scores":[2]*4}):
            with self.assertRaises(ValueError):
                score.validate(dict(trial,**changes))
        with self.assertRaises(ValueError):
            score.unique([("id","W01"), ("id","W02")])

    def test_task_packets_exclude_keys(self):
        prompts = {(role,mode):writing.brief(role,mode) for role in probe.ROLES for mode in probe.MODES}
        packet = probe.packet(prompts)
        self.assertEqual(len(packet),14)
        for row in packet:
            self.assertEqual(set(row), {"id","task","instructions"})
        self.assertEqual([r["id"] for r in packet],score.IDS)

    def test_replay_scores_and_baseline(self):
        result = score.verify()
        self.assertEqual(sum(result["paired"].values()),14)
        for trial in ("baseline","revised"):
            r = score.read(trial+".json")
            self.assertEqual(len(r["matrix"]),42)
            self.assertTrue(all(t["ok"] for t in r["matrix"]))
            self.assertEqual([row["id"] for row in r["trials"]],
                             [f"C{k:02}" for k in range(1,6)]+[f"F{k:02}" for k in range(1,15)])
            self.assertFalse(any(t["crash"] for t in r["trials"]))
            self.assertTrue(all(t["ok"] for t in r["trials"][:5]))
            self.assertEqual(sum(t["ok"] for t in r["trials"][5:]),5 if trial=="baseline" else 14)

    def test_long_reading_criteria(self):
        row = dict(scores=[8]*8, notes=["题中条件"]*8, blockers=[])
        self.assertTrue(reading.assess(row)["passes"])
        for change in ({"blockers":["关键方向错误"]}, {"scores":[10]*7+[6]}, {"scores":[7]*8}):
            self.assertFalse(reading.assess(dict(row, **change))["passes"])
        for change in ({"scores":[True]*8}, {"scores":[10]*7}, {"notes":"缺少八项评语记录"}):
            with self.assertRaises(ValueError):
                reading.assess(dict(row, **change))

    def test_long_pairs_have_the_same_context(self):
        first, second = map(reading.packet, reading.READERS)
        for book in reading.BOOKS:
            self.assertEqual(first[book]["facts"],second[book]["facts"])
            for a,b in (("L","R"),("R","L")):
                self.assertEqual(first[book][a],second[book][b])
                self.assertEqual(set(first[book][a]),set("ABCDEF"))
                self.assertTrue(all(v.strip() for v in first[book][a].values()))

    def test_misplaced_argument_is_not_echoed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = probe.command(probe.REPO,Path(tmp),"brief","摘要","--mode",probe.MARK)
            self.assertNotEqual(p.returncode,0)
            self.assertNotIn(probe.MARK,p.stdout+p.stderr)
            self.assertEqual(list(Path(tmp).iterdir()),[])
