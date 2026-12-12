"""Post hoc near-uniform training with exactly the original sample budget."""
import json
from pathlib import Path
import sys

import numpy as np
import torch
import train


def subsets(c, labels, rank, total):
    mask = np.zeros((2, 5, 50000), bool)
    for s,seed in enumerate(train.SEEDS):
        gen = np.random.default_rng(seed)
        order = gen.permutation(c)
        if not np.array_equal(order, rank[s]):
            raise ValueError("class order differs")
        sizes = np.repeat((total // c)[:, None], c, 1)
        for i,n in enumerate(total):
            sizes[i,order[:n % c]] += 1
        for cls in range(c):
            ids = gen.permutation(np.flatnonzero(labels == cls))
            for i in range(2):
                mask[i,s,ids[:sizes[i,cls]]] = True
    return mask


def ce(features, y, mask):
    """Ten heads in a single batch. Use identical random numbers for sample indices."""
    draws = []
    for i in range(2):
        for s,seed in enumerate(train.SEEDS):
            gen = np.random.default_rng(10000*seed+i+1)
            draws.append(gen.choice(np.flatnonzero(mask[i,s]),size=(320,256)))
    index = torch.as_tensor(np.stack(draws,axis=1),device=train.DEVICE)
    label = torch.as_tensor(y.astype(np.int64),device=train.DEVICE)[index]
    x = torch.nn.functional.pad(torch.as_tensor(features,device=train.DEVICE),(0,1),value=1)
    w = x.new_zeros(10,x.shape[1],int(y.max())+1)
    v = torch.zeros_like(w)
    for ids,cls in zip(index.unbind(),label.unbind()):
        b = x[ids]
        err = b.bmm(w).log_softmax(-1).exp()
        neg = -torch.ones_like(cls,dtype=x.dtype)
        err.scatter_add_(2,cls.unsqueeze(-1),neg.unsqueeze(-1))
        dw = b.transpose(1,2).bmm(err/256)
        v.mul_(.9).add_(dw).add_(w,alpha=.0001)
        w.add_(v,alpha=-.08)
    if not torch.isfinite(w).all().item():
        raise ArithmeticError("non-finite weights")
    return torch.matmul(x[50000:],w).argmax(-1).byte().cpu().numpy().reshape(2,5,-1)


def run(path):
    cache = train.ROOT.parent / "local/vision-cache"
    record = json.loads((path/"training.json").read_text())
    if record["script"] != train.sha(Path(train.__file__)):
        raise ValueError("training script changed")
    arrays = {}
    for c in (10,100):
        ds = f"C{c}"
        with np.load(path/(ds+".npz")) as a:
            labels, rank = a["labels"], a["rank"]
            total = a["counts"][1:,0].sum(-1)
        mask = subsets(c,labels,rank,total)
        arrays[ds+"_train"] = mask
        rows = []
        for name in train.MODELS:
            z = cache/f"{ds}-{name}-{record['script'][:12]}.npy"
            if train.sha(z)!=z.with_suffix(".sha256").read_text():
                raise ValueError("encoder cache not verified")
            rows.append(ce(np.load(z,allow_pickle=False),labels,mask))
        arrays[ds+"_pred"] = np.stack(rows)
    train.write(path/"control.npz",lambda f:np.savez_compressed(f,**arrays))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
