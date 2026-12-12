"""Independent check of the two official archives and one five-head refit.

Run from the project root using the training environment:
python evaluation/vision/crosscheck.py local/run2 local/vision-cache
Add --no-fit to check the data, predictions and effects without torch.
No training or reporting module is imported. No file is modified.
"""
from argparse import ArgumentParser
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import tarfile

import numpy as np


def require(ok, what):
    if not ok:
        raise ValueError(what)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for raw in iter(lambda: f.read(1 << 20), b""):
            h.update(raw)
    return h.hexdigest()


def archive(cache, classes):
    # Build a multimap of row indices from the untouched 3,072-byte channel data.
    official = {10: "c4a38c50a1bc5f3a1c5537f2155ab9d68f9f25eb1ed8d9ddda3db29a59bca1dd",
                100: "58a81ae192c23a4be8b1804d68e518ed807d710a4eb253b1f2a199162a40d8ec"}
    file = cache / f"c{classes}.tgz"
    require(digest(file) == official[classes], "CIFAR checksum")
    width = 3073 if classes == 10 else 3074
    labels = np.empty(60000, dtype=np.uint8)
    seen = defaultdict(list)
    with tarfile.open(file, "r|gz") as f:
        counted = set()
        for member in f:
            if not (member.isfile() and member.name.endswith(".bin")):
                continue
            name = Path(member.name).name
            if "test" in name:
                start = 50000
            elif classes == 100:
                start = 0
            else:
                start = 10000 * (int(Path(name).stem.split("_")[-1]) - 1)
            n = 50000 if (classes == 100 and start == 0) else 10000
            require(member.size == n * width and start not in counted, "CIFAR batch")
            counted.add(start)
            with f.extractfile(member) as stream:
                for row in range(start, start+n):
                    item = stream.read(width)
                    labels[row] = item[width-3073]
                    seen[hashlib.blake2b(item[-3072:]).digest()].append(row)
    require(counted == ({0,50000} if classes == 100 else set(range(0,60000,10000))),
            "missing batch")
    shared, inside, dup = {}, 0, []
    test_groups, train_conflicts = [], 0
    for ids in seen.values():
        if len(ids) < 2:
            continue
        idx = [i for i in ids if i < 50000]
        test = sorted(i-50000 for i in ids if i >= 50000)
        if idx:
            inside += len(idx)-1
            train_conflicts += int(len(set(labels[idx])) > 1)
            shared.update({i:idx for i in test})
        if len(test) >= 2:
            test_groups.append(test)
        dup.extend(test[1:])
    return labels, shared, inside, sorted(dup), sorted(test_groups), train_conflicts


def streams(y, selected, seed, level):
    # Instead of taking offsets in a sorted flat vector, index a padded member list.
    gen = np.random.default_rng(10000*seed + level)
    active = np.where(selected)[0]
    shape = (320,256)
    uniform = active[gen.integers(active.size, size=shape)]
    counts = np.bincount(y[active])
    c = len(counts)
    groups = np.full((c, max(counts)), -1, dtype=np.int64)
    for k, num in enumerate(counts):
        groups[k,:num] = np.where(selected & (y == k))[0]
    chosen = gen.integers(c, size=shape)
    balanced = groups[chosen, gen.integers(counts[chosen])]
    require(balanced.min() >= 0, "RS padding selected")
    return uniform, balanced


def f1(y, pred, c):
    hits = np.bincount(y[y == pred], minlength=c)
    return 200 * np.mean(hits / (np.bincount(y, minlength=c) + np.bincount(pred, minlength=c)))


def check(run, cache, c):
    y, shared, duptrain, duptest, pairs, conflicts = archive(cache, c)
    with np.load(run / f"C{c}.npz", allow_pickle=False) as f:
        truth, labels, order, counts, member, predictions = (
            f[k] for k in ("truth", "labels", "rank", "counts", "train", "pred"))
    require(np.array_equal(np.r_[labels, truth], y), "archive labels")
    require(predictions.shape == (2,3,5,8,10000) and predictions.max() < c
            and predictions.min() >= 0, "prediction domain")
    clean = np.ones(10000, bool)
    clean[sorted(set(shared) | set(duptest))] = False
    strict = clean.copy()
    for group in pairs:
        strict[group] = False
    # A match counts once per TEST row even if there are multiple training copies.
    def matches(train_mask):
        return sum(int(train_mask[rows].any()) for rows in shared.values())

    reported = {"repeated_train":duptrain, "repeated_test":duptest,
                "shared_test":sorted(shared), "kept":int(clean.sum()),
                "train_conflicting_groups":conflicts,
                "test_repeat_groups":pairs,
                "test_conflicting_groups":sum(len(set(truth[g])) > 1 for g in pairs),
                "shared_conflicting_rows":sorted(k for k, idx in shared.items()
                                                 if np.any(labels[idx] != truth[k])),
                "strict_kept":int(strict.sum())}
    overlap = {}
    for j, ratio in enumerate((1,10,100)):
        alloc = [int(np.floor((50000//c) * ratio**(-k/(c-1)) + 1e-9)) for k in range(c)]
        level = []
        for i, seed in enumerate(range(41,46)):
            gen = np.random.default_rng(seed)
            rank = gen.permutation(c)
            require(np.array_equal(order[i], rank), "rank")
            scheduled = np.take(alloc, rank.argsort())
            require(np.array_equal(counts[j,i], scheduled), "class sizes")
            keep = np.zeros(50000, bool)
            for k in range(c):
                members = np.where(labels == k)[0]
                gen.shuffle(members)
                keep[members[:scheduled[k]]] = True
            require(np.array_equal(keep, member[j,i]), "membership")
            sample = [matches(keep)]
            if shared:
                for draw in streams(labels, keep, seed, j):
                    used = np.zeros(50000, bool)
                    used[draw] = True
                    require(not (used & ~keep).any(), "sample outside split")
                    sample.append(matches(used))
            pred = predictions[:,j,i][:,[0,5,6,7]]
            require((np.diff(scheduled[pred], axis=1) <= 0).all(), "LA moved to higher count")
            if j == 0:
                require((pred == pred[:,:1]).all(), "equal prior")
            level.append(sample)
        if shared:
            overlap[str(ratio)] = level
    reported["overlap_by_seed_selected_plain_rs"] = overlap
    for b, model in enumerate(["R18","MV2"]):
        values = {}
        for name, mask in [("full", np.ones(10000,bool)), ("filtered",clean), ("strict",strict)]:
            effects = []
            for i,pred in enumerate(predictions[b,2]):
                yy = truth[mask]
                prior = counts[2,i] / counts[2,i].sum()
                macro = [f1(yy, pred[m,mask], c) for m in (0,6,3)]
                acc = [100 * np.dot(prior, np.bincount(yy[yy == pred[m,mask]], minlength=c)
                                    / np.bincount(yy, minlength=c)) for m in (0,6)]
                effects.append(macro + acc)
            ce, la, rs, ce_weighted, la_weighted = np.array(effects).T
            values[name] = dict(ce=float(ce.mean()), la=float(la.mean()), rs=float(rs.mean()),
                                delta=float((la-ce).mean()), minimum=float((la-ce).min()),
                                weighted_acc_ce=float(ce_weighted.mean()),
                                weighted_acc_la=float(la_weighted.mean()))
        reported[model] = values
    return reported


def refit(run, cache, features=None):
    """Check one cell using scalar losses and autograd, not an explicit gradient."""
    import torch
    from torch.nn.functional import cross_entropy

    # CIFAR-100, ResNet-18, ratio 100, seed 41. Train five heads concurrently.
    with np.load(run / "C100.npz", allow_pickle=False) as f:
        y, keep = f["labels"], f["train"][2,0]
        expected, truth = f["pred"][0,2,0], f["truth"]
    if features is None:
        script = json.loads((run/"training.json").read_text("utf8"))["script"]
        require(len(script) == 64 and all(x in "0123456789abcdef" for x in script), "script digest")
        features = cache / ("C100-R18-" + script[:12] + ".npy")
    require(digest(features) == features.with_suffix(".sha256").read_text("ascii").strip(),
            "feature cache checksum")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    z = np.load(features, allow_pickle=False)
    require(z.shape == (60000,512) and np.allclose(np.linalg.norm(z, axis=1), 10., atol=2e-5),
            "feature norms")
    X = torch.as_tensor(z, device=device)
    n = torch.tensor(np.bincount(y[keep]), device=device, dtype=X.dtype)
    prior = n / n.sum()
    a = torch.rsqrt(n)
    w = torch.stack([torch.ones_like(n), a / torch.dot(a,prior), 1/(100*prior)])
    plain, rs = streams(y, keep, 41, 2)
    rows = np.stack([plain,plain,plain,rs,plain], axis=1)
    idx = torch.as_tensor(rows, device=device)
    target = torch.tensor(y[rows], device=device, dtype=torch.long)
    W = torch.nn.Parameter(X.new_zeros((5,512,100)))
    bias = torch.nn.Parameter(X.new_zeros((5,1,100)))
    opt = torch.optim.SGD([W,bias], lr=.08, momentum=.9, weight_decay=1e-4)
    for batch, lab in zip(idx.unbind(0),target.unbind(0)):
        opt.zero_grad(set_to_none=True)
        scores = torch.bmm(X[batch], W) + bias
        loss = cross_entropy(scores.flatten(0,1), lab.flatten(), reduction="none").view(5,256)
        weighted = (loss[:3] * w.gather(1,lab[:3])).sum(0)
        focal = ((1-torch.exp(-loss[4]))**2) * loss[4]
        (weighted + loss[3] + focal).mean().backward()
        opt.step()
    with torch.inference_mode():
        scores = X[50000:] @ W + bias
        la = scores[0] - X.new_tensor([.5,1,1.5])[:,None,None] * prior.log()
        scores = torch.cat([scores,la])
        require(torch.isfinite(scores).all().item(), "nonfinite score")
        result = scores.argmax(-1).cpu().numpy()
        margin = scores.topk(2).values.diff(dim=-1).abs().squeeze(-1).cpu().numpy()
    mismatch = result != expected
    return {"device":device, "torch":str(torch.__version__), "numpy":np.__version__,
            "tested":int(result.size), "disagreements":mismatch.sum(1).tolist(),
            "max_margin_of_disagreements":float(margin[mismatch].max(initial=0.)),
            "correct":(result == truth).sum(1).tolist()}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--no-fit", action="store_true")
    parser.add_argument("--features", type=Path, help="explicit C100-R18 .npy with .sha256 sidecar")
    args = parser.parse_args()
    result = {f"C{n}":check(args.run,args.cache,n) for n in (10,100)}
    if not args.no_fit:
        result["refit"] = refit(args.run, args.cache, args.features)
    print(json.dumps(result, indent=2))
    if not args.no_fit and any(result["refit"]["disagreements"]):
        raise SystemExit(1)
