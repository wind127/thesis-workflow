"""Frozen image encoders and vectorized linear heads. No private data or credentials."""
import argparse
import hashlib
import json
import tarfile
import time
import urllib.request
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from torchvision import models

ROOT = Path(__file__).resolve().parent
SEEDS = range(41, 46)
RATIOS = (1, 10, 100)
MODELS = ("R18", "MV2")
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
BATCH = 256


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def write(path, fn):
    tmp = path.with_suffix(path.suffix + ".part")
    with tmp.open("wb") as f:
        fn(f)
    tmp.replace(path)


def sources(cache):
    for name, (url, expected) in json.loads((ROOT / "assets.json").read_text()).items():
        path = cache / name
        if not path.exists():
            def download(out):
                with urllib.request.urlopen(url, timeout=300) as src:
                    for block in iter(lambda: src.read(1 << 20), b""):
                        out.write(block)
            write(path, download)
        if sha(path) != expected:
            raise ValueError(f"unverified input {name}")


def dataset(cache, c):
    files = (["data_batch_%d.bin" % i for i in range(1, 6)] + ["test_batch.bin"]
             if c == 10 else ["train.bin", "test.bin"])
    parts = {}
    width = 3073 if c == 10 else 3074
    with tarfile.open(cache / f"c{c}.tgz", "r:gz") as t:
        for m in t:
            name = Path(m.name).name
            if m.isfile() and name in files:
                with t.extractfile(m) as f:
                    parts[name] = np.frombuffer(f.read(), np.uint8).reshape(-1, width)
    data = np.concatenate([parts[k] for k in files])
    assert data.shape == (60000, width)
    y = data[:, -3073].copy()
    for p in (y[:50000], y[50000:]):
        if not np.array_equal(np.bincount(p), np.full(c, len(p)//c)):
            raise ValueError("bad class counts")
    return data[:, -3072:].reshape(-1, 3, 32, 32), y


def clock():
    if DEVICE == "cuda":
        torch.cuda.synchronize()
    return time.perf_counter()


@torch.inference_mode()
def encode(cache, name, images):
    if name == "R18":
        net, weights = models.resnet18(), "resnet18-f37072fd.pth"
    else:
        net, weights = models.mobilenet_v2(), "mobilenet_v2-7ebf99e0.pth"
    net.load_state_dict(torch.load(cache / weights, weights_only=True, map_location="cpu"))
    if name == "R18":
        net.fc = torch.nn.Identity()
    else:
        net.classifier = torch.nn.Identity()
    net = net.eval().to(DEVICE, memory_format=torch.channels_last)
    mean = torch.tensor([.485, .456, .406], device=DEVICE)[None, :, None, None]
    std = torch.tensor([.229, .224, .225], device=DEVICE)[None, :, None, None]
    x = torch.as_tensor(images.copy(), device=DEVICE)
    rows = []
    for raw in x.split(BATCH):
        raw = raw.contiguous(memory_format=torch.channels_last).float() / 255
        up = F.interpolate(raw, (96, 96), mode="bilinear", align_corners=False)
        rows.append(F.normalize(net((up - mean) / std), dim=1) * 10)
    return torch.cat(rows).cpu().numpy()


def layout(y, c):
    rank = np.empty((5, c), np.int64)
    counts = np.empty((3, 5, c), np.int64)
    train = np.zeros((3, 5, 50000), bool)
    for s, seed in enumerate(SEEDS):
        gen = np.random.default_rng(seed)
        rank[s] = gen.permutation(c)
        for j, r in enumerate(RATIOS):
            counts[j, s, rank[s]] = [int(50000//c * r**(-k/(c-1)) + 1e-9) for k in range(c)]
        for cls in range(c):
            ids = gen.permutation(np.flatnonzero(y[:50000] == cls))
            for j in range(3):
                train[j, s, ids[:counts[j, s, cls]]] = True
    return dict(rank=rank, counts=counts, train=train, labels=y[:50000], truth=y[50000:])


def draw(y, split, j, steps, n):
    """Paired streams for all encoders. RS uses a uniform class, then a uniform member."""
    seq = []
    for s in range(n):
        gen = np.random.default_rng(10000 * SEEDS[s] + j)
        ids = np.flatnonzero(split["train"][j, s])
        count = split["counts"][j, s]
        group = ids[np.argsort(y[ids], kind="stable")]
        plain = gen.choice(ids, size=(steps, BATCH))
        classes = gen.integers(len(count), size=plain.shape)
        rs = group[(count.cumsum() - count)[classes] + gen.integers(count[classes])]
        seq.append(np.stack([plain, plain, plain, rs, plain], axis=1))
    return np.concatenate(seq, axis=1)


def fit(z, y, split, j, pilot=False):
    n, steps = (1, 64) if pilot else (5, 320)
    count = split["counts"][j, :n]
    c, d = count.shape[1], z.shape[1]
    t0 = clock()
    ids = draw(y, split, j, steps, n)
    targets = torch.tensor(y[ids].astype(np.int64), device=DEVICE)
    idx = torch.as_tensor(ids, device=DEVICE)
    freq = torch.tensor(count, dtype=torch.float32, device=DEVICE)
    weight = freq[:, None, :] ** torch.tensor([0., -.5, -1., 0., 0.], device=DEVICE)[None, :, None]
    weight /= (weight * freq[:, None, :]).sum(-1, keepdim=True) / freq.sum(-1)[:, None, None]
    weight = weight.reshape(-1, c)
    gamma = torch.tensor([0., 0., 0., 0., 2.], device=DEVICE).repeat(n)[:, None]
    # Explicit SGD updates are equivalent to mean-loss autograd, checked on the pilot.
    w = z.new_zeros(n * 5, d + 1, c)
    v = torch.zeros_like(w)
    x = F.pad(z, (0, 1), value=1)
    t1 = clock()
    for i in range(steps):
        b = x[idx[i]]
        lab = targets[i]
        logits = b.bmm(w)
        lp = logits.log_softmax(-1)
        correct = lp.gather(2, lab.unsqueeze(-1)).squeeze(-1)
        p = correct.exp()
        factor = torch.where(gamma > 0, (1-p).square() - 2*p*(1-p)*correct, 1.)
        grad = lp.exp().scatter_add_(2, lab.unsqueeze(-1), -torch.ones_like(correct).unsqueeze(-1))
        grad *= (factor * weight.gather(1, lab) / BATCH).unsqueeze(-1)
        dw = b.transpose(1, 2).bmm(grad)
        if pilot and i == 4:
            with torch.enable_grad():
                ref = w.detach().clone().requires_grad_(True)
                actual = b.bmm(ref).log_softmax(-1).gather(2, lab.unsqueeze(-1)).squeeze(-1)
                loss = -(actual * (1-actual.exp())**gamma * weight.gather(1, lab)).sum() / BATCH
                torch.testing.assert_close(torch.autograd.grad(loss, ref)[0], dw, atol=2e-6, rtol=1e-4)
        v.mul_(.9).add_(dw).add_(w, alpha=.0001)
        w.add_(v, alpha=-.08)
    t2 = clock()
    # The pilot only uses training inputs.
    test = x[:10000] if pilot else x[50000:]
    base = torch.matmul(test, w).reshape(n, 5, len(test), c)
    log_prior = (freq / freq.sum(-1, keepdim=True)).log()
    if j == 0:
        post = base[:, :1].expand(-1, 3, -1, -1)  # common offset cancels
    else:
        tau = z.new_tensor([.5, 1., 1.5])[None, :, None, None]
        post = base[:, :1] - tau * log_prior[:, None, None, :]
    pred = torch.cat([base.argmax(-1), post.argmax(-1)], 1).byte().cpu().numpy()
    if not torch.isfinite(base).all().item():
        raise ArithmeticError("non-finite scores")
    return pred, dict(sample=t1-t0, fit=t2-t1, infer=clock()-t2)


def run(cache, out, pilot=False):
    out.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    sources(cache)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    torch.manual_seed(41)
    if DEVICE == 'cuda':
        torch.cuda.reset_peak_memory_stats()
    stats = {"device": DEVICE, "torch": str(torch.__version__), "numpy": np.__version__,
             "script": sha(Path(__file__)), "pilot": pilot, "events": []}
    if DEVICE == 'cuda':
        stats.update(gpu=torch.cuda.get_device_name(), cuda=torch.version.cuda)
    for c in ([100] if pilot else [10, 100]):
        t = clock()
        images, y = dataset(cache, c)
        split = layout(y, c)
        stats["events"].append(dict(c=c, load=clock()-t))
        results = []
        for name in MODELS:
            path = cache / f"C{c}-{name}-{stats['script'][:12]}.npy"
            check = path.with_suffix(".sha256")
            t = clock()
            cached = not pilot and check.is_file() and path.is_file() and check.read_text() == sha(path)
            if cached:
                feats = np.load(path, allow_pickle=False)
            else:
                feats = encode(cache, name, images[:2048] if pilot else images)
                if not pilot:
                    write(path, lambda f: np.save(f, feats))
                    write(check, lambda f: f.write(sha(path).encode()))
            if pilot:
                feats = np.tile(feats, (25, 1))[:50000]
            z = torch.as_tensor(feats, device=DEVICE)
            stats["events"].append(dict(c=c, model=name, cached=cached, encode=clock()-t))
            print(stats["events"][-1], flush=True)
            by_ratio = []
            for j in ([2] if pilot else range(3)):
                pred, times = fit(z, y, split, j, pilot)
                stats["events"].append(dict(c=c, model=name, ratio=RATIOS[j], **times))
                print(stats["events"][-1], flush=True)
                by_ratio.append(pred)
            results.append(by_ratio)
            del z, feats
        if not pilot:
            target = out / f"C{c}.npz"
            write(target, lambda f: np.savez_compressed(f, pred=np.asarray(results), **split))
        del images
    if DEVICE == "cuda":
        stats["peak_mib"] = torch.cuda.max_memory_allocated() / 2**20
    print("peak MiB", stats.get("peak_mib"))
    write(out / ("pilot.json" if pilot else "training.json"),
          lambda f: f.write(json.dumps(stats, indent=2).encode()))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("--cache", type=Path, default=ROOT.parent/"local/vision-cache")
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    run(a.cache, a.directory, a.pilot)
