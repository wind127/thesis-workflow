"""Small, hand-computable numerical controls. No model files or corpus required."""
import csv
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

try:
    import numpy as np
except ImportError:
    np = None
else:
    from evaluation import metrics


@unittest.skipIf(np is None, "需要 NumPy")
class NumericalAuditTest(unittest.TestCase):
    def test_macro_and_pair_direction(self):
        y = np.array([0, 0, 1, 1])
        p = np.array([0, 1, 1, 1])
        r = np.array([0, 1, 0, 0])
        acc, f1 = metrics._decisions(y, p, 2)
        self.assertEqual(acc, .75)
        self.assertAlmostEqual(f1, (2/3 + 4/5)/2)
        self.assertEqual(metrics._four_cells(p == y, r == y), [1, 2, 0, 1])
        self.assertEqual(metrics._four_cells(r == y, p == y), [1, 0, 2, 1])
        # For an unobserved class the zero-denominator convention yields zero.
        self.assertAlmostEqual(metrics._decisions(y, y, 3)[1], 2/3)

    def test_pair_rows_ignore_order_but_not_substitutions(self):
        pred = np.zeros((1, 3, 4, 2), dtype=int)
        pred[0, 2, 3] = [1, 1]
        pack = dict(labels=np.array([1, 0]), pred=pred, test=np.array([7, 8]))
        header = "id,label,A,B,group\n"
        row1, row2 = "127-8,0,0,1,b\n", "127-7,1,0,1,c\n"
        with TemporaryDirectory() as tmp, patch.object(metrics, "SEEDS", [127]):
            file = Path(tmp) / "cases.csv"
            file.write_text(header+row1+row2, encoding="utf8")
            metrics._pair_rows(file, pack)
            file.write_text(header+row1+row1, encoding="utf8")
            with self.assertRaises(KeyError):
                metrics._pair_rows(file, pack)
            file.write_text(header+row1+row2.replace(",c", ",b"), encoding="utf8")
            with self.assertRaises(ValueError):
                metrics._pair_rows(file, pack)

    def test_csv_rounding_and_duplicate_draw(self):
        key = ("D", 127, 2, "W")
        point = dict.fromkeys(metrics.EXPORTED, .5)
        index = {key: dict(beta=2., raw=point, cal=point)}
        facts = {key: (.25, 1/3)}
        columns = ["dataset", "seed", "k", "method", "accuracy", "macro_f1", "beta",
                   "raw_nll", "raw_brier", "raw_confidence", "raw_ece",
                   "cal_nll", "cal_brier", "cal_confidence", "cal_ece"]
        values = [*key, .25, .33333333, 2, *([.5]*8)]
        with TemporaryDirectory() as tmp:
            file = Path(tmp)/"metrics.csv"

            def store(*lines):
                with file.open("w", encoding="utf8", newline="") as stream:
                    csv.writer(stream).writerows([columns, *lines])

            store(values)
            metrics._exported(file, index, facts)
            store(values, values)
            with self.assertRaises(KeyError):
                metrics._exported(file, index, facts)
            values[5] = .33333334
            store(values)
            with self.assertRaises(ValueError):
                metrics._exported(file, index, facts)

    def test_probability_constraints(self):
        # Three correct binary decisions with p_true=.8 and one with p_true=.2.
        loss = -.75*math.log(.8)-.25*math.log(.2)
        point = dict(beta=1., accuracy=.75, nll=loss, confidence=.8, ece=.05,
                     over=.05, under=0., brier=.38)
        row = dict(k=1, beta=1., raw=point, cal=point.copy(), dev_nll_raw=loss, dev_nll_cal=loss)
        metrics._probability(row, .75, 2)
        for change in (dict(accuracy=.76), dict(beta=0.), dict(nll=0.), dict(brier=.1),
                       dict(ece=.06), dict(confidence=1.), dict(nll=float("nan"))):
            with self.subTest(field=next(iter(change))), self.assertRaises(ValueError):
                metrics._probability(dict(row, cal={**point, **change}), .75, 2)

    def test_bin_mass_hits_and_loss(self):
        def at12(value):
            return [0]*12 + [value, 0, 0]

        point = dict(confidence=.8, ece=.05, top_tie=0, flat=0,
                     wrong_nll=-.25*math.log(.2), right_nll=-.75*math.log(.8),
                     bins=dict(size=at12(4), mass=at12(3.2), hits=at12(3)),
                     by_bins=dict.fromkeys(("5", "10", "15", "30"), .05),
                     high={t: dict(total=0, wrong=0) for t in ("0.9", "0.99")})
        point["nll"] = point["wrong_nll"] + point["right_nll"]
        metrics._bins(point, 4, 3)
        for field, value in (("mass", 3.3), ("size", 5), ("hits", 2)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                metrics._bins(dict(point, bins={**point["bins"], field: at12(value)}), 4, 3)
        with self.assertRaises(ValueError):
            metrics._bins(dict(point, nll=point["nll"]+.01), 4, 3)
        point["high"]["0.9"]["total"] = 1
        with self.assertRaises(ValueError):
            metrics._bins(point, 4, 3)

    def test_empty_directory_fails_without_disclosing_paths(self):
        with TemporaryDirectory() as tmp:
            found = metrics.audit(Path(tmp))
        self.assertTrue(found and all(found.values()))
        self.assertNotIn(tmp, str(found))
