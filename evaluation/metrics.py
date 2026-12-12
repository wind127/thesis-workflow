"""Independent numerical audit of an intent-adaptation-v1 run, without model access.

Class decisions are recoverable exactly. Per-class probabilities are not saved,
so for NLL/Brier we check identities and reaggregate the recorded statistics.
The repository's approved input and array fingerprints are external to the run.
"""
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean, stdev
from zipfile import BadZipFile

import numpy as np


STUDY = Path(__file__).resolve().parents[1] / "study"
# Classes, train pool size, index of first test row, test examples per class.
SETS = {"CLINC150": (150, 15000, 18000, 30), "BANKING77": (77, 9233, 10003, 40)}
SEEDS = range(127, 137)
SHOTS = (1, 2, 4, 8, 16)
METHODS = ("W", "P", "C", "R")
STATS = ("nll", "brier", "accuracy", "confidence", "ece", "over", "under", "beta")
EXPORTED = ("nll", "brier", "confidence", "ece")
EPS = 1e-10


def _require(value):
    if not value:
        raise ValueError("invalid measurement")


def _equal(actual, expected):
    """Compare numbers at unrounded precision, keeping count fields integral."""
    if isinstance(expected, dict):
        _require(isinstance(actual, dict) and actual.keys() == expected.keys())
        for key in expected:
            _equal(actual[key], expected[key])
    elif isinstance(expected, list):
        _require(isinstance(actual, list))
        for a, b in zip(actual, expected, strict=True):
            _equal(a, b)
    elif isinstance(expected, (float, np.floating)):
        _require(type(actual) in (int, float) and abs(actual - expected) <= EPS)
    else:
        _require(type(actual) == type(expected) and actual == expected)


def _unique(pairs):
    result = dict(pairs)
    _require(len(pairs) == len(result))
    return result


def _read(path):
    return json.loads(path.read_text(encoding="utf8"), object_pairs_hook=_unique)


def _digest(array):
    return hashlib.sha256(array.astype("<i8", copy=False).tobytes()).hexdigest()


def _check_members(ds, pack, reference, profile):
    classes, pool_size, start, per_class = SETS[ds]
    n = classes * per_class
    parts = np.concatenate([pack[k] for k in ("pool", "dev", "test")])
    _require(len(parts) == len(np.unique(parts)))
    _require(pack["pool"].shape == (pool_size,) and pack["dev"].shape == (classes * 10,))
    _require(np.array_equal(pack["test"], np.arange(start, start+n)))
    lengths = pack["lengths"]
    _require(lengths.shape == (start+n,) and (lengths > 0).all())
    _require(((parts >= 0) & (parts < len(lengths))).all())
    for part in ("pool", "dev", "test"):
        info = profile["splits"][part]
        sizes = lengths[pack[part]]
        _equal(info["rows"], len(sizes))
        _equal(info["lengths"], dict(min=int(sizes.min()), max=int(sizes.max()),
                                     median=float(np.median(sizes)), mean=float(sizes.mean()),
                                     le_12=int((sizes <= 12).sum()), gt_32=int((sizes > 32).sum()),
                                     gt_256=int((sizes > 256).sum())))
    support = pack["support"]
    _require(support.shape == (len(SEEDS), classes, max(SHOTS)))
    _require(np.isin(support, pack["pool"]).all())
    _require(all(np.unique(x).size == x.size for x in support))
    for k in SHOTS:
        item = profile["support"][str(k)]
        _equal(item["labels_support"], classes*k)
        _equal(item["labels_total"], classes*k+len(pack["dev"]))
        _equal(item["union"], int(np.unique(support[:, :, :k]).size))
    for key in ("support", "test", "dev", "pool", "lengths", "labels"):
        _require(pack[key].dtype.kind in "iu" and _digest(pack[key]) == reference["arrays"][key])


def _decisions(y, p, classes):
    """Derive macro F1 from counts using 2 TP / (actual + predicted)."""
    hits = p == y
    population = np.bincount(y, minlength=classes) + np.bincount(p, minlength=classes)
    tp = np.bincount(y[hits], minlength=classes)
    f1 = np.divide(2*tp, population, out=np.zeros(classes), where=population > 0)
    return float(hits.mean()), float(f1.mean())


def _four_cells(a, b):
    # Two-bit index: both right, P only, alternative only, both wrong.
    return np.bincount((2*(~a) + (~b)).ravel(), minlength=4).tolist()


def _scores(pack, facts, ds):
    y = pack["labels"]
    hits = pack["pred"] == y
    result = {}
    for j, k in enumerate(SHOTS):
        result[str(k)] = entries = {}
        for m, method in enumerate(METHODS):
            rows = [facts[ds, seed, k, method] for seed in SEEDS]
            values, f1 = zip(*rows)
            entries[method] = item = dict(mean=100*fmean(values), sd=100*stdev(values),
                                           f1=100*fmean(f1))
            if method in ("R", "C"):
                a, b = hits[:, j, 1], hits[:, j, m]
                both, loss, gain, neither = _four_cells(a, b)
                change = b.sum(axis=1) - a.sum(axis=1)
                diff = (100 * change / len(y)).tolist()
                item["paired"] = dict(gain=gain, loss=loss, tie_right=both, tie_wrong=neither,
                                      positive=int((change > 0).sum()), lo=min(diff), hi=max(diff),
                                      delta=fmean(diff), sd=stdev(diff))
                if k == 4:
                    net = np.bincount(y, weights=b.sum(axis=0) - a.sum(axis=0))
                    item["by_label"] = (100 * net / (np.bincount(y) * len(SEEDS))).tolist()
    return result


def _pair_rows(file, pack):
    y = pack["labels"].tolist()
    ids = pack["test"].tolist()
    a, b = (pack["pred"][:, 2, i].tolist() for i in (1, 3))
    expected = {}
    for seed, left, right in zip(SEEDS, a, b, strict=True):
        for idx, truth, p, r in zip(ids, y, left, right, strict=True):
            tag = ("a" if r == truth else "b") if p == truth else ("c" if r == truth else "d")
            expected[f"{seed}-{idx}"] = [str(truth), str(p), str(r), tag]
    with file.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f, strict=True)
        _require(next(rows) == ["id", "label", "A", "B", "group"])
        for uid, *fields in rows:
            _require(expected.pop(uid) == fields)
    _require(not expected)


def _pair_counts(pack):
    hit = pack["pred"][:, 2] == pack["labels"]
    a, b, c, d = _four_cells(hit[:, 1], hit[:, 3])
    return dict(n=a+b+c+d, correct_A=a+b, correct_B=a+c, groups=dict(a=a, b=b, c=c, d=d))


def _exported(path, index, facts):
    columns = ["dataset", "seed", "k", "method", "accuracy", "macro_f1", "beta"]
    columns += [f"{phase}_{key}" for phase in ("raw", "cal") for key in EXPORTED]
    pending = set(facts)
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f, strict=True)
        _require(next(rows) == columns)
        for ds, seed, k, method, *values in rows:
            key = ds, int(seed), int(k), method
            pending.remove(key)
            row = index[key]
            full = [*facts[key], row["beta"]]
            full += [row[phase][name] for phase in ("raw", "cal") for name in EXPORTED]
            for printed, value in zip(values, full, strict=True):
                _require(abs(float(printed) - value) <= 5.001e-9)
    _require(not pending)


def _probability(row, accuracy, classes):
    _require(all(math.isfinite(row[k]) for k in ("dev_nll_raw", "dev_nll_cal")))
    _require(0 <= row["dev_nll_cal"] <= row["dev_nll_raw"] + EPS)
    _equal(row["raw"]["beta"], 1.0)
    _equal(row["beta"], row["cal"]["beta"])
    small = row["budget"] if row["k"] == 4 else {}
    _require(set(small) == ({"1", "2", "5"} if row["k"] == 4 else set()))
    for point in [row["raw"], row["cal"], *small.values()]:
        _require(all(type(point[k]) in (float, int) and math.isfinite(point[k]) for k in STATS))
        _equal(point["accuracy"], accuracy)
        _require(.01 <= point["beta"] <= 200 and 1/classes - EPS <= point["confidence"] <= 1)
        # A wrong prediction puts at most half the mass on the true label.
        _require(point["nll"] + EPS >= (1-accuracy)*math.log(2))
        _require((1-accuracy)*.5 - EPS <= point["brier"] <= 2)
        over, under = point["over"], point["under"]
        _require(min(over, under) >= 0 and point["ece"] <= 1)
        _equal(point["ece"], over + under)
        _equal(point["confidence"], accuracy + over - under)


def _bins(point, n, correct):
    counts = point["bins"]
    size, mass, hits = (np.asarray(counts[k]) for k in ("size", "mass", "hits"))
    _require(size.shape == hits.shape == mass.shape == (15,))
    _require(size.dtype.kind in "iu" and hits.dtype.kind in "iu" and mass.dtype.kind in "iuf")
    _require(np.all((hits >= 0) & (hits <= size)) and size.sum() == n and hits.sum() == correct)
    left = np.arange(15) / 15
    _require(np.all(mass + EPS >= left * size) and np.all(mass <= (left + 1/15) * size + EPS))
    _equal(point["confidence"], mass.sum()/n)
    diff = mass - hits
    by = point["by_bins"]
    _equal(by["5"], abs(diff.reshape(5, 3).sum(axis=1)).sum()/n)
    _equal(by["15"], abs(diff).sum()/n)
    _equal(point["ece"], abs(diff).sum()/n)
    _require(by["5"] <= by["10"] + EPS and max(by["10"], by["15"]) <= by["30"] + EPS <= 1+EPS)
    _require(min(point["wrong_nll"], point["right_nll"]) >= 0)
    _equal(point["nll"], point["wrong_nll"] + point["right_nll"])
    _require(type(point["flat"]) == type(point["top_tie"]) == int)
    _require(0 <= point["flat"] <= point["top_tie"] <= n)
    prev_right, prev_wrong = correct, n - correct
    for threshold in ("0.9", "0.99"):
        record = point["high"][threshold]
        wrong, total = record["wrong"], record["total"]
        _require(type(wrong) == type(total) == int)
        _require(0 <= wrong <= prev_wrong and 0 <= total-wrong <= prev_right)
        # A threshold can cut one bin. All records above that bin must be
        # included, and none below it may be counted as high confidence.
        cutoff = int(15 * float(threshold))
        for values, count in ((size, total), (hits, total-wrong), (size-hits, wrong)):
            _require(values[cutoff+1:].sum() <= count <= values[cutoff:].sum())
        prev_right, prev_wrong = total-wrong, wrong


def _calibration(rows):
    """Reduce draws via Python statistics, keeping pooled bins separate."""
    report = {}
    for phase in ("raw", "cal"):
        data = {key: [r[phase][key] for r in rows] for key in STATS}
        report[phase] = {key: fmean(values) for key, values in data.items()}
        report[phase+"_sd"] = {key: stdev(values) for key, values in data.items()}
        report["dev_nll_"+phase] = fmean(r["dev_nll_"+phase] for r in rows)
    report["beta"] = fmean(r["beta"] for r in rows)
    report["beta_at_bound"] = sum(r["beta"] in (.01, 200) for r in rows)
    report["improved"] = {k: sum(r["raw"][k] > r["cal"][k] for r in rows)
                          for k in ("ece", "brier", "nll")}
    if rows[0]["k"] != 4:
        return report
    full = [r["cal"] for r in rows]
    report["budget"] = {}
    for key in ("1", "2", "5", "10"):
        group = full if key == "10" else [r["budget"][key] for r in rows]
        means = {k: fmean(m[k] for m in group) for k in STATS}
        means["lower_than_full"] = sum(x["nll"] < y["nll"] for x, y in zip(group, full))
        means["sd_beta"] = stdev(m["beta"] for m in group)
        report["budget"][key] = means
    for k in ("flat", "top_tie", "wrong_nll", "right_nll"):
        report[k] = fmean(m[k] for m in full)
    report["high"] = {t: {k: fmean(m["high"][t][k] for m in full) for k in ("total", "wrong")}
                      for t in ("0.9", "0.99")}
    report["by_bins"] = {k: fmean(m["by_bins"][k] for m in full) for k in ("5", "10", "15", "30")}
    report["bins"] = bins = {
        k: [sum(col) for col in zip(*(m["bins"][k] for m in full), strict=True)]
        for k in ("mass", "hits", "size")
    }
    report["pooled_ece"] = sum(abs(a-b) for a,b in zip(bins["mass"], bins["hits"])) / sum(bins["size"])
    return report


def _calibration_summary(index, ds):
    report = {str(k): {m: _calibration([index[ds, s, k, m] for s in SEEDS]) for m in METHODS}
              for k in SHOTS}
    report["4"]["R"]["paired_with_P"] = changes = {}
    for metric in EXPORTED:
        diff = [index[ds, s, 4, "R"]["cal"][metric] - index[ds, s, 4, "P"]["cal"][metric]
                for s in SEEDS]
        changes[metric] = dict(mean=fmean(diff), sd=stdev(diff), min=min(diff), max=max(diff),
                               positive=sum(x > 0 for x in diff), negative=sum(x < 0 for x in diff))
    return report


def _extension(item, pack, reference):
    y = pack["labels"]
    count = int(y.max()) + 1
    truth = np.tile(y, len(SEEDS)).astype(np.int64)
    a, b = (pack["pred"][:, 2, i].ravel() for i in (1, 3))
    _equal(item["norm"][1], 100*(a == truth).mean())
    _equal(item["norm"][2], 100*(b == truth).mean())
    _equal(item["lambda"][1][:2], item["norm"][2:])
    _equal(np.round(item["lambda"], 2).tolist(), reference["sweep"])
    _equal(item["excluded"], reference["excluded"])
    _equal(item["contrasts"], reference["paths"])
    left, right = [np.bincount(truth*count + pred, minlength=count**2).reshape(count, count)
                   for pred in (a, b)]
    delta = right-left
    np.fill_diagonal(delta, 0)
    for pos, entry in zip((delta.argmin(), delta.argmax()), item["contrasts"], strict=True):
        i, j = divmod(int(pos), count)
        _equal(entry[:2], [i, j])
        _equal(entry[-2:], [int(left[i, j]), int(right[i, j])])


def audit(run: Path) -> dict[str, str]:
    """Read a run without writing to it. The only public errors are fixed strings."""
    results = {}
    packs, reference, facts, index = {}, {}, {}, {}

    def check(name, message, fn):
        try:
            fn()
        except (ArithmeticError, ValueError, LookupError, TypeError, AttributeError,
                OSError, EOFError, BadZipFile, csv.Error, StopIteration, RecursionError):
            results[name] = message
        else:
            results[name] = ""

    def inputs():
        _equal(_read(run/"protocol.json"), _read(STUDY/"protocol.json"))
        _equal(_read(run/"assets.json"), _read(STUDY/"assets.json"))
        rows = _read(run/"metrics.json")
        for r in rows:
            _require(type(r["seed"]) == type(r["k"]) == int)
            index[r["dataset"], r["seed"], r["k"], r["method"]] = r
        expected = {(d, s, k, m) for d in SETS for s in SEEDS for k in SHOTS for m in METHODS}
        _require(len(index) == len(rows) and index.keys() == expected)

    def membership():
        reference.update(_read(STUDY/"reference.json"))
        for ds in SETS:
            with np.load(run/(ds+".npz"), allow_pickle=False) as data:
                packs[ds] = dict(data)
        profile = _read(run/"profile.json")
        for ds in SETS:
            _check_members(ds, packs[ds], reference[ds], profile[ds])

    def predictions():
        evidence = _read(run/"evidence.json")
        for ds, (classes, _, _, per_class) in SETS.items():
            y, p = packs[ds]["labels"], packs[ds]["pred"]
            _require(y.shape == (classes*per_class,) and y.dtype.kind in "iu")
            _require(p.shape == (len(SEEDS), len(SHOTS), len(METHODS), len(y)))
            _require(p.dtype.kind in "iu" and p.min() >= 0 and p.max() < classes)
            _require(y.min() >= 0 and y.max() < classes and (np.bincount(y) == per_class).all())
            for i, seed in enumerate(SEEDS):
                for j, k in enumerate(SHOTS):
                    for m, method in enumerate(METHODS):
                        facts[ds, seed, k, method] = _decisions(y, p[i, j, m], classes)
        for ds in SETS:
            _require(_digest(packs[ds]["pred"]) == reference[ds]["arrays"]["pred"])
        _equal(evidence, reference)

    def metrics(field):
        _require(index.keys() == facts.keys() and bool(index))
        for key, (acc, f1) in facts.items():
            row = index[key]
            if field == "accuracy":
                for phase in ("raw", "cal"):
                    _equal(row[phase]["accuracy"], acc)
            elif field == "macro_f1":
                _equal(row["f1"], f1)
            elif field == "probabilities":
                _probability(row, acc, SETS[key[0]][0])
            elif field == "bins" and key[2] == 4:
                n = len(packs[key[0]]["test"])
                for phase in ("raw", "cal"):
                    _bins(row[phase], n, round(acc*n))

    def summaries(file, expected):
        _equal(_read(run/(file+".json")), {d: expected(d) for d in SETS})

    def pair_rows():
        for ds in SETS:
            _pair_rows(run/(ds+"-pairs.csv"), packs[ds])

    def extension():
        extra = _read(run/"extension.json")
        for ds in SETS:
            _extension(extra[ds], packs[ds], reference[ds])

    check("protocol", "实验协议、输入清单或四元组覆盖不符", inputs)
    check("membership", "成员、标签、长度、支持量或分区摘要不符", membership)
    check("predictions", "预测数组、测试标签或存档证据与参考版不符", predictions)
    check("accuracy", "原始或校准准确率与逐条判定不符", lambda: metrics("accuracy"))
    check("macro_f1", "宏平均 F1 与逐类计数不符", lambda: metrics("macro_f1"))
    check("metrics_csv", "指标 CSV 行键或八位小数不符", lambda: _exported(run/"metrics.csv", index, facts))
    check("scores", "分类均值、离散度、类别或配对差值不符",
          lambda: summaries("scores", lambda ds: _scores(packs[ds], facts, ds)))
    check("pair_rows", "配对 CSV 的编号、预测或分组不符", pair_rows)
    check("pair_counts", "配对四格计数或分母不符", lambda: summaries("paired", lambda ds: _pair_counts(packs[ds])))
    check("probabilities", "概率指标、温度范围或标注预算矛盾", lambda: metrics("probabilities"))
    check("bins", "四例分箱、损失分解或高置信计数矛盾", lambda: metrics("bins"))
    check("calibration", "校准汇总、分箱合并或逐轮差不符",
          lambda: summaries("calibration", lambda ds: _calibration_summary(index, ds)))
    check("extension", "探索性对照、重合行数或有向误判变化不符", extension)
    return results
