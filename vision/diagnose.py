"""Independent descriptive follow-up for chapters 5 and 6, using only NumPy.

Example: python vision/diagnose.py local/run --json local/diagnostics.json
Read the original NPZ outputs. No weights, GPU, image archive or retraining needed.
Run vision/audit.py separately for input provenance and artifact validation.
"""
import argparse
import json
from pathlib import Path

import numpy as np

METHODS = ("CE", "W05", "W", "RS", "FL", "LA05", "LA", "LA15")
STRENGTH = (0, 5, 6, 7)
BACKBONES = ("R18", "MV2")


def replay(labels, train, order, seed):
    """Reconstruct r=100 sample identities under NumPy 1.26.4; not a saved event log."""
    eligible = np.flatnonzero(train)
    rng = np.random.default_rng(seed * 10_000 + 2)
    plain = rng.choice(eligible, size=(320, 256))
    counts = np.bincount(labels[eligible], minlength=len(order))
    by_class = eligible[np.argsort(labels[eligible], kind="stable")]
    category = rng.integers(len(order), size=plain.shape)
    start = np.r_[0, counts.cumsum()[:-1]]
    rs = by_class[start[category] + rng.integers(counts[category])]
    if not np.array_equal(labels[rs], category):
        raise ValueError("class-conditional draw mismatch")
    n = len(order) // 5
    result = {}
    for name, draws in (("uniform", plain), ("RS", rs)):
        seen = np.unique(draws)
        last = labels[draws] == order[-1]
        result[name] = {
            "distinct": len(seen),
            "coverage_pct": 100 * len(seen) / len(eligible),
            "distinct_head": int(np.isin(labels[seen], order[:n]).sum()),
            "distinct_tail": int(np.isin(labels[seen], order[-n:]).sum()),
            "last_class_draws": int(last.sum()),
            "batches_without_last_class": int((~last.any(axis=1)).sum()),
        }
    return result


def describe(p, truth, order, counts):
    """Calculate counts by row, with true and predicted group membership distinguished."""
    c = len(order)
    rank = np.argsort(order)
    correct = p == truth
    ce, la = correct[0], correct[6]
    pair = {
        "both_right": int((ce & la).sum()),
        "corrected": int((~ce & la).sum()),
        "new_error": int((ce & ~la).sum()),
        "both_wrong": int((~ce & ~la).sum()),
        "both_wrong_label_changed": int((~ce & ~la & (p[0] != p[6])).sum()),
    }
    different = np.count_nonzero(p[:, None] != p[None, :], axis=2)
    if different[0, 6] != pair["corrected"] + pair["new_error"] + pair["both_wrong_label_changed"]:
        raise ValueError("CE/LA pair decomposition")
    # Counts are compared directly. Ties in n_c must not be broken via class rank here.
    shifts = {}
    for i, j in zip(STRENGTH, STRENGTH[1:]):
        a, b = counts[p[i]], counts[p[j]]
        shifts[f"{METHODS[i]}_to_{METHODS[j]}"] = {
            "toward_rarer": int((b < a).sum()),
            "toward_commoner": int((b > a).sum()),
            "changed_at_equal_count": int(((a == b) & (p[i] != p[j])).sum()),
        }
    h = c // 5
    tail = rank[truth] >= c - h
    methods = {}
    for i, name in enumerate(METHODS):
        cm_count = np.bincount(truth[correct[i]], minlength=c)
        recall = 100 * cm_count[order] / np.bincount(truth, minlength=c)[order]
        tagged = rank[p[i]] >= c - h
        hits = int((tail & correct[i]).sum())
        within = int((tail & tagged & ~correct[i]).sum())
        outside = int((~tail & tagged).sum())
        if hits + within + outside != int(tagged.sum()):
            raise ValueError("tail output decomposition")
        methods[name] = {
            "never_predicted": c - len(np.unique(p[i])),
            "head_pct": float(recall[:h].mean()),
            "middle_pct": float(recall[h:-h].mean()),
            "tail_pct": float(recall[-h:].mean()),
            "decile_pct": recall.reshape(10, -1).mean(axis=1).tolist(),
            "tail_outputs": int(tagged.sum()),
            "tail_correct": hits,
            "tail_internal_error": within,
            "tail_from_outside": outside,
        }
    return {"by_method": methods, "CE_to_LA": pair, "different": different.tolist(),
            "shifts": shifts}


def analyze(directory):
    """Retain all 60 paired cells; the row/column order of different is METHODS."""
    out = {}
    for c in (10, 100):
        with np.load(Path(directory) / f"C{c}.npz", allow_pickle=False) as f:
            pred, truth, labels = f["pred"], f["truth"], f["labels"]
            train, order, counts = f["train"], f["rank"], f["counts"]
        draws, rows = [], []
        for s, seed in enumerate(range(41, 46)):
            draws.append({"seed": seed, **replay(labels, train[2, s], order[s], seed)})
            for b, backbone in enumerate(BACKBONES):
                for j, ratio in enumerate((1, 10, 100)):
                    detail = describe(pred[b, j, s], truth, order[s], counts[j, s])
                    rows.append({"backbone": backbone, "ratio": ratio, "seed": seed, **detail})
        out[f"C{c}"] = {"different_order": list(METHODS), "cells": rows, "draws_r100": draws}
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--json", type=Path, help="write a new file instead of stdout")
    args = parser.parse_args()
    report = json.dumps(analyze(args.directory), allow_nan=False, indent=2)
    if args.json is None:
        print(report)
    else:
        with args.json.open("x", encoding="utf8", newline="\n") as f:
            f.write(report + "\n")


if __name__ == "__main__":
    main()
