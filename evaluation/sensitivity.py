"""Post-hoc sensitivity checks for the published four-shot intent study.

No study functions are imported. Uses the same cached embeddings and saved
support draws. Only aggregate counts and scores are printed.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.special import logsumexp
from tokenizers import Tokenizer


def _check(ok):
    if not ok:
        raise ValueError("invalid inputs or failed reproduction")


def _read(path):
    return json.loads(path.read_text(encoding="utf8"))


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rows(cache, ds):
    if ds == "CLINC150":
        x = _read(cache / "clinc.json")
        return [row for part in ("train", "val", "test") for row in x[part]]
    rows = []
    for part in ("train", "test"):
        with (cache / f"{part}.csv").open(encoding="utf-8-sig", newline="") as f:
            rows.extend((r["text"], r["category"]) for r in csv.DictReader(f))
    return rows


def _vectors(cache, ds, strings, assets, run):
    # Identify the bank belonging to this run, even if several versions coexist.
    source = run["source_sha256"]["study/corpus.py"]
    key = source + json.dumps(assets) + json.dumps(strings, ensure_ascii=False)
    digest = hashlib.sha256(key.encode()).hexdigest()[:16]
    dest = cache / f"{ds}-{digest}.npz"
    _check(_digest(dest) == dest.with_suffix(".sha256").read_text("ascii").strip())
    with np.load(dest, allow_pickle=False) as data:
        x = data["vectors"].astype(float)
    _check(x.shape == (len(strings), 384) and np.isfinite(x).all())
    _check(np.allclose(np.linalg.norm(x, axis=1), 1, rtol=0, atol=1e-5))
    return x


def _overlap(tokens, saved):
    test = saved["test"]
    masks = []
    for split in ("pool", "dev"):
        keys = {tokens[i] for i in saved[split]}
        masks.append(np.array([tokens[i] in keys for i in test]))
    keep = ~(masks[0] | masks[1])
    _check(keep.any())
    labels = saved["labels"]
    pred = saved["pred"][:, 2]
    p, r = pred[:, 1] == labels, pred[:, 3] == labels
    return {
        "test_rows": len(test),
        "matches_pool": int(masks[0].sum()),
        "matches_calibration": int(masks[1].sum()),
        "excluded_union": int((~keep).sum()),
        "p_accuracy_pct": float(p[:, keep].mean() * 100),
        "r_accuracy_pct": float(r[:, keep].mean() * 100),
        "r_minus_p_pp": float((r[:, keep].astype(int) - p[:, keep]).mean() * 100),
    }


def _score(scores, labels, expected, beta):
    logits = scores * beta
    logp = logits - logsumexp(logits, axis=1, keepdims=True)
    probs = np.exp(logp)
    pred = probs.argmax(axis=1)
    _check(np.array_equal(pred, expected))
    conf = probs.max(axis=1)
    bins = np.minimum((15 * conf).astype(int), 14)
    gaps = np.bincount(bins, weights=conf - (pred == labels), minlength=15)
    return [-logp[np.arange(len(labels)), labels].mean(), np.abs(gaps).sum() / len(labels)]


def _scales(x, saved, records, ds):
    q = x[saved["test"]]
    groups = {"unit": [], "fixed_sqrt_d": [], "fitted": []}
    for index, members in enumerate(saved["support"]):
        row = records[ds, 127 + index]
        centers = x[members[:, :4]].sum(axis=1)
        lengths = np.linalg.norm(centers, axis=1, keepdims=True)
        _check((lengths > 0).all())
        scores = (q @ (centers / lengths).T).round(12)
        expected = saved["pred"][index, 2, 1]
        scales = {"unit": 1.0, "fixed_sqrt_d": np.sqrt(x.shape[1]), "fitted": row["beta"]}
        for name, beta in scales.items():
            _check(0.01 <= beta <= 200)
            values = _score(scores, saved["labels"], expected, beta)
            if name != "fixed_sqrt_d":
                phase = row["cal" if name == "fitted" else "raw"]
                _check(np.allclose(values, [phase["nll"], phase["ece"]], rtol=0, atol=1e-10))
            groups[name].append(values)
    _check(len(groups["unit"]) == 10)
    return {name: {"nll": float(nll), "ece15_pct": float(ece * 100)}
            for name, points in groups.items() for nll, ece in [np.mean(points, axis=0)]}


def analyze(cache: Path, out: Path, run=None) -> dict:
    if run is None:
        run = _read(out / "run.json")
    assets = _read(out / "assets.json")
    cfg = _read(out / "protocol.json")
    _check(cfg["datasets"] == ["CLINC150", "BANKING77"]
           and cfg["shots"] == [1, 2, 4, 8, 16]
           and cfg["methods"] == ["W", "P", "C", "R"]
           and cfg["seeds"] == list(range(127, 137))
           and cfg["ece_bins"] == 15 and cfg["score_digits"] == 12)
    for name in ("tokenizer.json", "clinc.json", "train.csv", "test.csv"):
        _check(_digest(cache / name) == assets[name][1] == run["inputs"][name])
    tok = Tokenizer.from_file(str(cache / "tokenizer.json"))
    tok.no_padding()
    tok.no_truncation()
    selected = [r for r in _read(out / "metrics.json") if r["k"] == 4 and r["method"] == "P"]
    records = {(r["dataset"], r["seed"]): r for r in selected}
    _check(len(records) == len(selected) == 20)
    result = {}
    for ds in cfg["datasets"]:
        lines, tags = zip(*_rows(cache, ds))
        ids = {label: j for j, label in enumerate(sorted(set(tags)))}
        y = np.array([ids[t] for t in tags])
        tokens = [tuple(t.ids) for t in tok.encode_batch(lines)]
        x = _vectors(cache, ds, lines, assets, run)
        with np.load(out / f"{ds}.npz", allow_pickle=False) as f:
            saved = {k: f[k] for k in ("test", "labels", "support", "pool", "dev", "lengths", "pred")}
        _check(np.array_equal(y[saved["test"]], saved["labels"]))
        _check(max(map(len, tokens)) <= 256)
        _check(np.array_equal(list(map(len, tokens)), saved["lengths"]))
        result[ds] = {"token_id_exclusion": _overlap(tokens, saved),
                      "p_on_full_test": _scales(x, saved, records, ds)}
    return {"post_hoc": True, "shots": 4, "draws": 10, "fixed_beta": float(np.sqrt(384)),
            "datasets": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    try:
        report = analyze(args.cache, args.run)
        print(json.dumps(report, indent=2, allow_nan=False))
    except (ValueError, TypeError, KeyError, IndexError, OSError, RuntimeError):
        print('{"error": "invalid inputs or sensitivity check failed"}', file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
