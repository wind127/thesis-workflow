"""Offline checks for the optional NLP study. No encoder weights or data downloads."""
import json
import math
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

STUDY = Path(__file__).resolve().parents[1] / "study"
DEPENDENCIES = ("numpy", "scipy", "sklearn", "threadpoolctl", "matplotlib")
MISSING = [name for name in DEPENDENCIES if find_spec(name) is None]
requires_study = unittest.skipIf(
    MISSING, "Install study/requirements.txt for missing packages: " + ", ".join(MISSING))
if not MISSING:
    import numpy as np
    from scipy.sparse import csr_matrix

    # Match the study entry point, which imports its siblings by filename.
    with patch.object(sys, "path", [str(STUDY), *sys.path]):
        import calibration
        import corpus
        import findings
        import learn


@requires_study
class SupportTests(unittest.TestCase):
    def test_protocol_matches_implemented_grid(self):
        cfg = corpus.CFG
        self.assertEqual(cfg["temperature_inverse"], [calibration.BETA_MIN, calibration.BETA_MAX])
        self.assertEqual(cfg["ece_bins"], calibration.BINS)
        self.assertEqual(cfg["calibration_per_class"], calibration.BUDGETS[-1])
        self.assertEqual(cfg["methods"], list(calibration.METHODS))
        self.assertEqual(cfg["datasets"], list(calibration.DATASETS))
        self.assertEqual(cfg["shots"], list(calibration.SHOTS))
        self.assertEqual(cfg["seeds"], list(range(127, 137)))

    def test_split_and_nested_draws(self):
        def records(n):
            return [[f"example {i}", label] for i in range(n) for label in ("b", "a")]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            train, dev, test = records(32), records(12), records(3)
            (root / "clinc.json").write_text(
                json.dumps({"train": train, "val": dev, "test": test}), encoding="utf8")
            for part, rows in (("train", train), ("test", test)):
                (root / f"{part}.csv").write_text(
                    "text,category\n" + "".join(f"{x},{y}\n" for x, y in rows), encoding="utf8")
            for ds, pool_size in (("CLINC150", 64), ("BANKING77", 44)):
                with self.subTest(dataset=ds):
                    data = corpus.load(root, ds)
                    self.assertEqual(data["names"], ["a", "b"])
                    self.assertEqual(len(data["pool"]), pool_size)
                    self.assertEqual(len(data["test"]), 6)
                    ids = np.concatenate([data[k] for k in ("pool", "dev", "test")])
                    self.assertEqual(len(set(ids)), len(ids))
                    self.assertTrue(np.all((data["dev"] >= 64) == (ds == "CLINC150")))
                    np.testing.assert_array_equal(np.bincount(data["y"][data["dev"]]), [10, 10])
                    support = corpus.draw(data, 127)
                    np.testing.assert_array_equal(support, corpus.draw(data, 127))
                    self.assertFalse(np.array_equal(support, corpus.draw(data, 128)))
                    self.assertEqual(len(set(support.ravel())), 32)
                    self.assertTrue(np.isin(support, data["pool"]).all())
                    for k in corpus.CFG["shots"]:
                        np.testing.assert_array_equal(data["y"][support[:, :k]], [[0]*k, [1]*k])

    def test_ridge_against_augmented_least_squares(self):
        rng = np.random.default_rng(70)
        for n, dim in [(3, 9), (6, 6), (9, 3)]:
            x = rng.normal(size=(n, dim))
            x[:, -1] = x[:, 0]  # Rank deficiency is handled by the penalty.
            y = np.eye(3)[np.arange(n) % 3]
            for lam in (0.1, 1.0, 10.0):
                ref = np.linalg.lstsq(
                    np.vstack([x, math.sqrt(lam) * np.eye(dim)]),
                    np.vstack([y, np.zeros((dim, 3))]), rcond=None)[0]
                for dual in (True, False, None):
                    with self.subTest(n=n, dim=dim, penalty=lam, dual=dual):
                        np.testing.assert_allclose(learn.ridge(x, y, lam, dual), ref, atol=1e-11)

    def test_readouts_match_support_only_reference(self):
        def unit(a):
            return a / np.linalg.norm(a)

        vectors = np.array([[1, 0], [0, 1], [-1, 0], [.6, .8], [0, -1], [.8, -.6]], float)
        words = csr_matrix([[1., 0.], [0., 1.], [0., 1.], [1., 0.], [0., 1.], [1., 0.]])
        support = np.array([[0, 3], [1, 2]])
        scores = dict(learn.readouts(vectors, words, support, np.array([4, 5])))
        self.assertEqual(tuple(scores), learn.METHODS)
        np.testing.assert_array_equal(scores["W"], [[0, 1], [1, 0]])
        x = vectors[support.ravel()]
        center = x.mean(0)
        p = [unit(vectors[a] + vectors[b]) for a, b in support]
        c = [unit(unit(vectors[a]-center) + unit(vectors[b]-center)) for a, b in support]
        np.testing.assert_allclose(scores["P"], vectors[4:] @ np.array(p).T, atol=1e-12)
        np.testing.assert_allclose(scores["C"], np.array([unit(z-center) for z in vectors[4:]])
                                   @ np.array(c).T, atol=1e-12)
        weights = np.linalg.solve(x.T @ x + np.eye(2), x.T @ np.eye(2)[[0, 0, 1, 1]])
        np.testing.assert_allclose(scores["R"], vectors[4:] @ weights, atol=1e-12)
        solo = dict(learn.readouts(vectors, words, support, np.array([4])))
        for name in scores:
            np.testing.assert_allclose(scores[name][:1], solo[name], atol=1e-12)


@requires_study
class CalibrationTests(unittest.TestCase):
    def test_exact_optimum_translation_and_bounds(self):
        z = np.tile([1., 0.], (4, 1))
        y = np.array([0, 0, 0, 1])
        # The common top probability at the unconstrained optimum is 3/4.
        self.assertAlmostEqual(calibration.fit_beta(z, y), math.log(3), places=9)
        shifted = z + np.array([1000., -500., 3000., 2.])[:, None]
        self.assertAlmostEqual(calibration.fit_beta(shifted, y), math.log(3), places=9)
        self.assertEqual(calibration.fit_beta(z, np.zeros(4, int)), calibration.BETA_MAX)
        self.assertEqual(calibration.fit_beta(z, np.ones(4, int)), calibration.BETA_MIN)
        self.assertEqual(calibration.fit_beta(np.zeros_like(z), y), 1.)

    def test_scores_and_ties(self):
        p = np.array([[.60, .35, .05], [.60, .05, .35]])
        y = np.array([1, 1])
        r = calibration.measure(np.log(p), y)
        self.assertAlmostEqual(r["nll"], -math.log(.35*.05)/2)
        self.assertAlmostEqual(r["brier"], (.785+1.385)/2)
        self.assertAlmostEqual(r["ece"], .60)
        self.assertAlmostEqual(r["wrong_nll"], r["nll"])
        # Include exact ties and probability 1 without computing log(0).
        r = calibration.measure([[0., 0.], [1000., 0.]], np.array([0, 1]))
        self.assertEqual((r["top_tie"], r["flat"], r["accuracy"]), (1, 1, .5))
        self.assertEqual(r["bins"]["size"][-1], 1)
        self.assertEqual(r["high"]["0.99"], {"total": 1, "wrong": 1})
        self.assertAlmostEqual(r["nll"], (math.log(2)+1000)/2)
        self.assertAlmostEqual(r["over"], .5)
        self.assertAlmostEqual(r["under"], .25)
        self.assertAlmostEqual(r["ece"], .75)

    def test_calibration_budget_and_test_label_isolation(self):
        y = np.tile([0, 1], 10)
        # Interleave two classes. Correct totals per class for U=1,2,5,10 are 0,1,4,6.
        hit = np.repeat([False, True, True, True, True, True, True, False, False, False], 2)
        dev = np.eye(2)[np.where(hit, y, 1-y)]
        test = np.array([[1., 0.], [0., 1.]])
        a = calibration.evaluate("demo", 127, 4, "P", dev, y, test, np.array([0, 1]))
        b = calibration.evaluate("demo", 127, 4, "P", dev, y, test, np.array([1, 0]))
        for record in (a, b):
            self.assertEqual(record["budget"]["1"]["beta"], calibration.BETA_MIN)
            self.assertEqual(record["budget"]["2"]["beta"], calibration.BETA_MIN)
            self.assertAlmostEqual(record["budget"]["5"]["beta"], math.log(4), places=9)
            self.assertAlmostEqual(record["beta"], math.log(1.5), places=9)
            self.assertLess(record["dev_nll_cal"], record["dev_nll_raw"])
            self.assertEqual(record["raw"]["accuracy"], record["cal"]["accuracy"])
        self.assertLess(a["cal"]["nll"], b["cal"]["nll"])
        with self.assertRaises(ValueError):
            calibration.evaluate("demo", 127, 4, "P", dev[:-1], y[:-1], test, y[:2])


@requires_study
class PairedTests(unittest.TestCase):
    def test_calibration_summaries_pair_by_seed(self):
        y = np.tile([0, 1], 10)
        z = np.eye(2)[y]
        good = calibration.evaluate("demo", 127, 4, "P", z, y, z[:2], y[:2])
        bad = calibration.evaluate("demo", 127, 4, "P", z, y, z[:2], 1-y[:2])
        rows = []
        for ds in calibration.DATASETS:
            for k in calibration.SHOTS:
                for m in calibration.METHODS:
                    for seed in corpus.CFG["seeds"]:
                        # R is wrong for the first 3 and P for the first 2 draws.
                        wrong = (m == "R" and seed < 130) or (m == "P" and seed < 129)
                        rows.append(dict(bad if wrong else good,
                                         dataset=ds, k=k, method=m, seed=seed))
        np.random.default_rng(0).shuffle(rows)
        summary = calibration.summarize(rows)
        for ds in calibration.DATASETS:
            pair = summary[ds]["4"]["R"]["paired_with_P"]["nll"]
            self.assertEqual((pair["positive"], pair["negative"]), (1, 0))
            self.assertAlmostEqual(pair["mean"], calibration.BETA_MAX/10)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            calibration.summarize(rows + [rows[0]])

    def test_paired_predictions_and_class_effects(self):
        y = np.array([0, 0, 1, 1, 2, 2])
        pred = np.tile([0, 0, 0, 1, 1, 2], (10, 5, 4, 1))
        pred[::2, :, 3] = [1, 2, 1, 1, 1, 2]
        pred[1::2, :, 3] = [0, 0, 1, 1, 2, 1]
        pack = dict(labels=y, pred=pred, lengths=np.arange(1, 7),
                    pool=np.array([0, 1]), dev=np.array([2, 3]), test=np.array([4, 5]))
        sets = {ds: pack for ds in findings.DS}
        rows = [
            dict(dataset=ds, method=m, seed=seed, k=k, f1=0,
                 raw={"accuracy": float((pred[i, j, h] == y).mean())})
            for ds in findings.DS for i, seed in enumerate(corpus.CFG["seeds"])
            for j, k in enumerate(findings.KS) for h, m in enumerate(findings.KEYS)]
        with tempfile.TemporaryDirectory() as tmp, patch.object(findings, "figure"):
            summary = findings.summary(Path(tmp), sets, rows)
        for ds in sets:
            r = summary[ds]["4"]["R"]
            p = r["paired"]
            self.assertEqual((p["gain"], p["loss"], p["tie_right"], p["tie_wrong"]),
                             (15, 15, 25, 5))
            self.assertEqual(p["positive"], 5)
            self.assertAlmostEqual(p["delta"], 0)
            self.assertAlmostEqual(p["sd"], 100/6 * math.sqrt(10/9))
            np.testing.assert_array_equal(r["by_label"], [-50, 50, 0])
            self.assertEqual(summary[ds]["4"]["C"]["paired"]["positive"], 0)


if __name__ == "__main__":
    unittest.main()
