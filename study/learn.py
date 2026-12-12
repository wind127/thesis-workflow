"""Few-shot readouts. Test labels are used only after predictions have been made."""
import csv
import json
from pathlib import Path
import numpy as np
from scipy.linalg import solve
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.preprocessing import normalize as normalize_sparse
from sklearn.metrics import f1_score
from threadpoolctl import threadpool_limits
from corpus import CFG, load, draw, encode, normalize, save
import calibration

METHODS = tuple(CFG["methods"])


def ridge(x, targets, lam=1.0, dual=None):
    # Avoid inverting an L*k square matrix when the feature dimension is smaller.
    if dual is None:
        dual = len(x) < x.shape[1]
    if dual:
        gram = x @ x.T
        gram.flat[::len(gram)+1] += lam
        return x.T @ solve(gram, targets, assume_a="pos")
    gram = x.T @ x
    gram.flat[::len(gram)+1] += lam
    return solve(gram, x.T @ targets, assume_a="pos")


def readouts(vec, words, support, query):
    L, k = support.shape
    ids = support.ravel()
    y = np.repeat(np.arange(L), k)
    by_class = csr_matrix((np.ones(len(ids)), (y, np.arange(len(ids)))), shape=(L, len(ids)))
    proto = normalize_sparse(by_class @ words[ids])
    yield "W", (words[query] @ proto.T).toarray()
    x, z = vec[ids], vec[query]
    yield "P", z @ normalize(by_class @ x).T
    center = x.mean(0)
    yield "C", normalize(z-center) @ normalize(by_class @ normalize(x-center)).T
    yield "R", z @ ridge(x, by_class.T.toarray(), CFG["ridge"])


def execute(cache, out):
    packs, metrics = {}, []
    for ds in CFG["datasets"]:
        d = load(cache, ds)
        vec, lengths = encode(d, cache)
        vec = vec.astype("float64")
        words = HashingVectorizer(ngram_range=(1, 2), n_features=2**18, norm="l2",
                                  alternate_sign=False).transform(d["x"])
        query = np.r_[d["dev"], d["test"]]
        m = len(d["dev"])
        y = d["y"]
        preds, draws = [], []
        for seed in CFG["seeds"]:
            sample = draw(d, seed)
            draws.append(sample)
            trial = []
            for k in CFG["shots"]:
                support = sample[:, :k]
                if np.intersect1d(support, query).size or not np.all(y[support] == np.arange(len(sample))[:, None]):
                    raise ValueError("混入评测记录或类别错位")
                trial_k = []
                for method, scores in readouts(vec, words, support, query):
                    if k == 1 and method == "P":
                        np.testing.assert_allclose(scores, vec[query] @ normalize(vec[support[:, 0]]).T,
                                                   rtol=0, atol=1e-12)
                    scores = scores.round(CFG["score_digits"])
                    yhat = scores[m:].argmax(1)
                    item = calibration.evaluate(ds, seed, k, method, scores[:m], y[d["dev"]],
                                                scores[m:], y[d["test"]])
                    if not np.isclose(item["cal"]["accuracy"], (yhat == y[d["test"]]).mean()):
                        raise ValueError("温度前后准确率不一致")
                    item["f1"] = float(f1_score(y[d["test"]], yhat, average="macro",
                                                labels=np.arange(len(sample)), zero_division=0))
                    metrics.append(item)
                    trial_k.append(yhat.astype("uint8"))
                trial.append(trial_k)
            preds.append(trial)
            print(f"{ds}  seed {seed}: {len(trial)*len(METHODS)} fits", flush=True)
        packs[ds] = dict(pred=np.asarray(preds), support=np.asarray(draws), labels=y[d["test"]],
                         test=d["test"], dev=d["dev"], pool=d["pool"], lengths=lengths)
        np.savez_compressed(out/(ds+".npz"), **packs[ds])
        save(out/"metrics.json", metrics)
    return packs, metrics


def run(cache, out):
    if (list(calibration.DATASETS) != CFG["datasets"] or list(calibration.SHOTS) != CFG["shots"]
            or list(calibration.METHODS) != CFG["methods"] or calibration.BINS != CFG["ece_bins"]
            or max(calibration.BUDGETS) != CFG["calibration_per_class"]
            or [calibration.BETA_MIN, calibration.BETA_MAX] != CFG["temperature_inverse"]):
        raise ValueError("校准实现与已锁定的实验协议不符")
    with threadpool_limits(limits=2, user_api="blas"):
        return execute(cache, out)


if __name__ == "__main__":
    import sys
    cache, out = map(Path, sys.argv[1:])
    out.mkdir(parents=True, exist_ok=True)
    run(cache, out)
