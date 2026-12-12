"""Aggregate corpus and support-set checks for chapters 3 and 4.

Run with python study/profile_data.py CACHE OUT after downloading the assets.
No text, feature strings, predictions or individual label names are exported.
"""
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.sparse import eye, kron
from sklearn.feature_extraction import FeatureHasher
from sklearn.feature_extraction.text import CountVectorizer, HashingVectorizer
from tokenizers import Tokenizer

from corpus import CFG, draw, load, save

PARTS = ("pool", "dev", "test")
KEYS = ("original", "lower_space", "word_sequence")
HASH_SIZE = 2**18


def _counts(a):
    x = np.asarray(a)
    return {"min": int(x.min()), "median": float(np.median(x)),
            "max": int(x.max()), "mean": float(x.mean())}


def _summary(sets):
    shared = {}
    for left, right in combinations(PARTS, 2):
        a, b = sets[left], sets[right]
        keys = a.keys() & b.keys()
        shared[left + "_" + right] = {
            "distinct_keys": len(keys),
            "disjoint_labels": sum(a[key].keys().isdisjoint(b[key]) for key in keys),
        }
    internal = {}
    for part, groups in sets.items():
        internal[part] = {
            "distinct_keys": len(groups),
            "conflicting_keys": sum(len(g) > 1 for g in groups.values()),
            "minimum_errors": sum(sum(g.values()) - max(g.values()) for g in groups.values()),
        }
    return {"cross_split": shared, "within_split": internal}


def _hashing(analyzer, texts, ids):
    # Each feature string is hashed on its own. Distinct terms may map to one column.
    features = sorted({f for i in ids for f in analyzer(texts[i])})
    counts = Counter(FeatureHasher(n_features=HASH_SIZE, input_type="string",
                                    alternate_sign=False).transform(([f] for f in features)).indices)
    return {"distinct_terms": len(features), "occupied_columns": len(counts),
            "multi_term_columns": sum(n > 1 for n in counts.values()),
            "largest_bucket": max(counts.values())}


def _support(d, draws, k, sizes, keys, words):
    indices = draws[:, :, :k].reshape(len(draws), -1)
    sets = [set(row) for row in indices]
    overlap = [len(a & b) for a, b in combinations(sets, 2)]
    answer = {
        "labels_support": int(len(sizes) * k),
        "labels_total": int(len(sizes) * k + len(d["dev"])),
        "pair_intersection": _counts(overlap),
        "expected_pair_intersection": float(np.sum(k**2 / sizes)),
        "union": len(set.union(*sets)),
        "expected_union": float(np.sum(sizes * (1 - (1 - k / sizes)**len(draws)))),
    }
    test = d["test"]
    # Count test ROWS, even when a string occurs twice within the test split.
    shared = {}
    for key_name, all_keys in keys.items():
        freq = Counter(all_keys[i] for i in test)
        shared[key_name] = _counts([
            sum(freq[key] for key in {all_keys[j] for j in row}) for row in indices
        ])
    answer["shared_test_rows"] = shared

    # The matrix product computes exact intersections of pre-hash unigram sets.
    # class_sum takes the union over k consecutive support rows of the same class.
    class_sum = kron(eye(len(sizes), dtype=np.int32), np.ones((1, k), dtype=np.int32),
                     format="csr")
    test_words = words[test]
    gold = d["y"][test]
    stats = defaultdict(list)
    for row in indices:
        per_class = class_sum @ words[row]
        per_class.data.fill(1)
        hits = test_words @ per_class.T
        counts = np.diff(hits.indptr)
        true_hit = np.asarray(hits[np.arange(len(test)), gold]).ravel()
        stats["no_true_class_match"].append(int((true_hit == 0).sum()))
        stats["no_match"].append(int((counts == 0).sum()))
        stats["all_classes_match"].append(int((counts == len(sizes)).sum()))
        stats["mean_class_matches"].append(float(counts.mean()))
    answer["lexical_means"] = {name: float(np.mean(values)) for name, values in stats.items()}
    answer["lexical_per_seed"] = dict(stats)
    return answer


def _profile(cache, out, name):
    d = load(cache, name)
    draws = np.stack([draw(d, seed) for seed in CFG["seeds"]])
    x, y = d["x"], d["y"]
    sizes = np.bincount(y[d["pool"]])
    tokenizer = Tokenizer.from_file(str(cache / "tokenizer.json"))
    tokenizer.no_padding()
    tokenizer.no_truncation()
    lengths = np.array([len(t.ids) for t in tokenizer.encode_batch(x)])
    if (out / (name + ".npz")).exists():
        with np.load(out / (name + ".npz"), allow_pickle=False) as results:
            for part in PARTS:
                np.testing.assert_array_equal(results[part], d[part])
            np.testing.assert_array_equal(results["support"], draws)
            np.testing.assert_array_equal(results["lengths"], lengths)

    hv = HashingVectorizer(ngram_range=(1, 2), n_features=HASH_SIZE,
                           alternate_sign=False, norm="l2")
    analyze = hv.build_analyzer()
    single = hv.build_tokenizer()
    keys = {"original": x,
            "lower_space": [" ".join(t.lower().split()) for t in x],
            "word_sequence": [tuple(single(t.lower())) for t in x]}
    overlaps = {}
    for key_name in KEYS:
        parts = {}
        for part in PARTS:
            groups = defaultdict(Counter)
            for i in d[part]:
                groups[keys[key_name][i]][int(y[i])] += 1
            parts[part] = groups
        overlaps[key_name] = _summary(parts)
    split = {}
    for part in PARTS:
        ids = d[part]
        ll = lengths[ids]
        split[part] = {
            "rows": len(ids), "class_sizes": _counts(np.bincount(y[ids])),
            "lengths": {**_counts(ll), "le_12": int((ll <= 12).sum()),
                        "gt_32": int((ll > 32).sum()), "gt_256": int((ll > 256).sum())},
            "hashing": _hashing(analyze, x, ids),
        }
    # A dictionary built here is used only to count shared words, never by the classifier.
    words = CountVectorizer(binary=True, dtype=np.int32).fit_transform(x)
    samples = {str(k): _support(d, draws, k, sizes, keys, words) for k in CFG["shots"]}
    n_train = (
        int(d["test"].min()) if name == "BANKING77" else len(d["pool"])
    )
    return {"splits": split, "overlap": overlaps,
            "original_train_class_sizes": _counts(np.bincount(y[:n_train])),
            "support": samples}


def run(cache: Path, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    report = {ds: _profile(cache, out, ds) for ds in CFG["datasets"]}
    save(out / "profile.json", report)
    return report


if __name__ == "__main__":
    import sys
    run(Path(sys.argv[1]), Path(sys.argv[2]))
