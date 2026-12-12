"""Recheck exact pixels directly in the verified CIFAR binary archives."""
import hashlib
import json
import tarfile
from pathlib import Path


def overlap(cache, c):
    tar = cache / f"c{c}.tgz"
    hashes = {}
    names = ([f"data_batch_{i}.bin" for i in range(1,6)] + ["test_batch.bin"]
             if c == 10 else ["train.bin", "test.bin"])
    width = 3073 + int(c == 100)
    with tarfile.open(tar, "r:gz") as parts:
        for entry in parts:
            key = Path(entry.name).name
            if key not in names:
                continue
            with parts.extractfile(entry) as src:
                hashes[key] = [hashlib.sha256(row[-3072:]).digest()
                               for row in iter(lambda: src.read(width), b"")]
    train = set(i for name in names[:-1] for i in hashes[name])
    test = hashes[names[-1]]
    seen = {}
    duplicates, prior = [], []
    for k, row in enumerate(test):
        if row in seen:
            duplicates.append(k)
            prior.append(seen[row])
        else:
            seen[row] = k
    matches = [k for k, row in enumerate(test) if row in train]
    return dict(repeated_train=50000-len(train), repeated_test=duplicates, matched=matches,
                exclude=sorted(set(duplicates + matches)),
                strict=sorted(set(duplicates + matches + prior)))


def check(cache):
    return {f"C{c}":overlap(cache,c) for c in (10,100)}


if __name__ == "__main__":
    import sys
    root = Path(__file__).resolve().parent
    actual = check(root.parent / "local/vision-cache")
    if actual != json.loads((root / "overlap.json").read_text("utf-8-sig")):
        raise ValueError("Unexpected test overlap")
    (Path(sys.argv[1])/"overlap.json").write_text(json.dumps(actual,indent=2)+"\n",encoding="utf8")
