"""Download pinned public artifacts, select examples and run a frozen sentence encoder."""
import csv
import hashlib
import http.client
import json
import os
from pathlib import Path
import tempfile
import time
import urllib.request
import numpy as np

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE/"protocol.json").read_text(encoding="utf8"))
LOCK = json.loads((HERE/"assets.json").read_text(encoding="utf8"))


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(2**20), b""):
            h.update(chunk)
    return h.hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2)+"\n",
                    encoding="utf8", newline="\n")


def acquire(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in LOCK.items():
        path = folder/name
        if path.exists():
            if sha(path) != expected:
                raise ValueError(f"{name} 摘要不符，请核实版本或选择新的缓存目录")
            continue
        print("download", name, flush=True)
        for attempt in range(3):
            try:
                with tempfile.TemporaryDirectory(dir=folder) as temp:
                    part = Path(temp)/"download"
                    with part.open("wb") as f, urllib.request.urlopen(url, timeout=120) as r:
                        for chunk in iter(lambda: r.read(2**20), b""):
                            f.write(chunk)
                    if sha(part) != expected:
                        raise OSError("unexpected content or incomplete response")
                    part.replace(path)
                break
            except (OSError, http.client.HTTPException) as exc:
                if attempt == 2:
                    raise OSError(f"{name} 下载失败或版本改变。可手动下载 assets.json 指定文件到缓存目录。") from exc
                time.sleep(2**attempt)


def normalize(x):
    scale = np.linalg.norm(x, axis=1, keepdims=True)
    return np.divide(x, scale, out=np.zeros_like(x), where=scale > 0)


def load(folder, name):
    if name == "CLINC150":
        raw = json.loads((folder/"clinc.json").read_text(encoding="utf8"))
        train, dev, test = (raw[k] for k in ("train", "val", "test"))
    elif name == "BANKING77":
        def read(part):
            with (folder/(part+".csv")).open(encoding="utf-8-sig", newline="") as f:
                return [(r["text"], r["category"]) for r in csv.DictReader(f)]
        train, test = read("train"), read("test")
        dev = []
    else:
        raise ValueError(name)
    rows = train + dev + test
    names = sorted({r[1] for r in train})
    ids = {label: j for j, label in enumerate(names)}
    y = np.array([ids[v] for _, v in rows], dtype=np.int32)
    pool = np.arange(len(train))
    source = np.arange(len(train), len(train)+len(dev)) if dev else pool
    rng = np.random.default_rng(CFG["calibration_seed"])
    cal = np.concatenate([rng.permutation(source[y[source] == c])[:CFG["calibration_per_class"]]
                          for c in range(len(names))])
    pool = np.setdiff1d(pool, cal)
    query = np.arange(len(rows)-len(test), len(rows))
    if len(np.unique(np.r_[pool, cal, query])) != len(pool)+len(cal)+len(query):
        raise ValueError("记录编号跨角色重复")
    groups = np.unique(y[query], return_counts=True)[1]
    if not np.all(groups == groups[0]) or len(names) != len(groups):
        raise ValueError("测试类别不齐或失衡")
    return dict(name=name, names=names, x=[row[0] for row in rows], y=y, pool=pool, dev=cal, test=query)


def draw(d, seed):
    rng = np.random.default_rng(seed)
    pool = d["pool"]
    chosen = np.stack([rng.permutation(pool[d["y"][pool] == c])[:max(CFG["shots"])]
                       for c in range(len(d["names"]))])
    if chosen.shape[1] != max(CFG["shots"]):
        raise ValueError("支持集样本不足")
    return chosen


def encode(d, cache):
    import onnxruntime as ort
    from tokenizers import Tokenizer
    # Cache keys include text order, model files and encoder implementation.
    key = hashlib.sha256((sha(Path(__file__)) + json.dumps(LOCK)
                          + json.dumps(d["x"], ensure_ascii=False)).encode()).hexdigest()[:16]
    dest = cache/(d["name"]+"-"+key+".npz")
    sig = dest.with_suffix(".sha256")
    if dest.exists() and sig.exists() and sha(dest) == sig.read_text(encoding="ascii").strip():
        with np.load(dest, allow_pickle=False) as a:
            return a["vectors"], a["lengths"]
    opt = ort.SessionOptions()
    opt.intra_op_num_threads = min(6, os.cpu_count() or 1)
    opt.inter_op_num_threads = 1
    session = ort.InferenceSession(str(cache/"model.onnx"), opt, providers=["CPUExecutionProvider"])
    tok = Tokenizer.from_file(str(cache/"tokenizer.json"))
    tok.no_padding()
    tok.no_truncation()
    tokens = tok.encode_batch(d["x"])
    lengths = np.array([len(t.ids) for t in tokens], dtype="int32")
    if np.any(lengths > 256):
        tok.enable_truncation(max_length=256)
        tokens = tok.encode_batch(d["x"])
    vec = np.empty((len(tokens), 384), dtype=np.float32)
    order = np.argsort(lengths, kind="stable")
    for start in range(0, len(order), 96):
        indices = order[start:start+96]
        seq = [tokens[i].ids for i in indices]
        ids = np.zeros((len(seq), max(map(len, seq))), dtype=np.int64)
        mask = np.zeros_like(ids)
        for j, values in enumerate(seq):
            ids[j, :len(values)] = values
            mask[j, :len(values)] = 1
        z = session.run(["last_hidden_state"], {"input_ids": ids, "attention_mask": mask,
                                                "token_type_ids": np.zeros_like(ids)})[0]
        pooled = (z*mask[:, :, None].astype(np.float32)).sum(1)/mask.sum(1, keepdims=True)
        vec[indices] = normalize(pooled)
        if start % 3840 == 0:
            print(d["name"], start+len(seq), "/", len(tokens), flush=True)
    if not np.isfinite(vec).all() or not np.allclose(np.linalg.norm(vec, axis=1), 1, atol=1e-5):
        raise ValueError("句向量未通过归一化检查")
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        path = Path(tmp)/"vectors.npz"
        np.savez(path, vectors=vec, lengths=lengths)
        path.replace(dest)
    sig.write_text(sha(dest), encoding="ascii")
    return vec, lengths
