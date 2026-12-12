"""Independent pre-archive validation. Does not import training or composition."""
import argparse
import csv
import hashlib
import itertools
import re
from pathlib import Path

import numpy as np

LABELS = {
    10: '3edb456524d5918aefded81f5aef7c32efab2a788211df998a4eb0c8957baa1f',
    100: '75e380d51ae23ac7a9861b27461653bcfb0bc33b5ba3d2e289b76b025197c81f',
}
METHODS = "CE W05 W RS FL LA05 LA LA15".split()
FIELDS = "dataset backbone ratio seed method acc macro head tail".split()
TITLE = "长尾分布下图像分类模型的训练策略与泛化性能研究"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def regular(root, name):
    p = root / name
    require(p.is_file() and not p.is_symlink(), "missing file")
    return p


def table(root):
    with regular(root, "metrics.csv").open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        require(next(reader) == FIELDS, "header")
        rows = {}
        for row in reader:
            key = tuple(row[:5])
            require(len(row) == 9 and key not in rows, "keys")
            rows[key] = np.array(row[5:], float)
    require(len(rows) == 480, "row count")
    return rows


def check_npz(root, c, rows):
    ds = "C" + str(c)
    with np.load(regular(root, ds+".npz"), allow_pickle=False) as f:
        specs = {"truth":((10000,), "u1"), "labels":((50000,), "u1"),
                 "pred":((2,3,5,8,10000), "u1"), "train":((3,5,50000), "?"),
                 "rank":((5,c), "i8"), "counts":((3,5,c), "i8")}
        require(sorted(f.files) == sorted(specs), "array keys")
        a = {k:f[k] for k in specs}
    for k, (shape, dtype) in specs.items():
        require(a[k].shape == shape and a[k].dtype == np.dtype(dtype), k+" shape/type")
    truth = a["truth"].astype(int)
    require(hashlib.sha256(a["labels"].tobytes() + a["truth"].tobytes()).hexdigest()
            == LABELS[c], "official labels/order")
    require(a["pred"].max() < c, "class domain")
    p = a["pred"][:,0]
    require((p[:,:,:3] == p[:,:,0:1]).all() and (p[:,:,5:] == p[:,:,0:1]).all(),
            "balanced symmetry")
    for s in range(5):
        gen = np.random.default_rng(41 + s)
        rank = gen.permutation(c)
        require(np.array_equal(a["rank"][s],rank), "class order")
        draws = [gen.permutation(np.nonzero(a["labels"] == k)[0]) for k in range(c)]
        for j,r in enumerate((1,10,100)):
            selected = np.zeros(50000, bool)
            for k,cls in enumerate(rank):
                n = int((50000//c)*r**(-k/(c-1)) + 1e-9)
                require(a["counts"][j,s,cls] == n, "draw count")
                selected[draws[cls][:n]] = True
            require(np.array_equal(selected, a["train"][j,s]), "membership")
            for b, model in enumerate(["R18","MV2"]):
                for m,method in enumerate(METHODS):
                    pred = a["pred"][b,j,s,m]
                    matrix = np.bincount(truth*c+pred, minlength=c*c).reshape(c,c)
                    hits = np.diag(matrix)
                    rec = hits[rank]/(10000//c)
                    perclass = 2*hits/(matrix.sum(0)+matrix.sum(1))
                    target = np.array([hits.sum()/10000, perclass.mean(),
                                       rec[:c//5].mean(), rec[-(c//5):].mean()])*100
                    key = (ds,model,str(r),str(s+41),method)
                    require(key in rows and np.all(np.abs(rows[key]-target) < .00000051),
                            "per-run metrics")


def document(root, rows):
    import pymupdf
    tex = regular(root, "main.tex").read_text("utf-8")
    require(TITLE in tex and tex.count(r"\begin{document}")==tex.count(r"\end{document}")==1
            and all("\\input{"+k+"}" in tex for k in
                    ("intro","method","results","analysis","discussion","refs","abstract","supplement")),
            "main structure")
    summary = regular(root, "summary.tex").read_text("utf-8")
    cells = [re.sub(r"\s+", "", line.split("%")[0]).rstrip("\\")
             for line in summary.splitlines() if re.match(r"\s*C\d+\s*&",line)]
    require(len(cells)==12, "summary count")
    with pymupdf.open(regular(root,"main.pdf")) as book:
        require(80<=len(book)<=90 and len(book.get_toc())>=30, "pages or bookmarks")
        pages = [re.sub(r"\s+", "", page.get_text()) for page in book]
        require(TITLE in pages[0] and "摘要" in pages[1] and
                "Abstract" in "".join(pages[2:5]), "title or abstracts")
        # Page headings are independent of the running header, TOC and bookmarks.
        for page_no, wanted in [(1, "摘要"), (2, "Abstract")]:
            page = book[page_no]
            spans = [s for block in page.get_text("dict")["blocks"]
                     for line in block.get("lines",[]) for s in line["spans"]]
            def words(top, bottom, minimum):
                return re.sub(r"\s+", "", "".join(s["text"] for s in spans
                    if top <= s["bbox"][1]/page.rect.height < bottom and s["size"]>=minimum))
            require(wanted in words(0,.11,9), "abstract running header")
            require(wanted == words(.11,.25,14), "abstract chapter heading")
        require(all(len(p)>55 and "??" not in p and "�" not in p for p in pages),
                "empty page or unresolved reference")
        require(len(set(pages))==len(pages), "repeated page")
        require(all(0<=link["page"]<len(book) for page in book for link in page.get_links()
                    if link["kind"]==pymupdf.LINK_GOTO), "link")
        text = "".join(pages)
        for d,b,r in itertools.product(["C10","C100"],["R18","MV2"],["1","10","100"]):
            means = np.mean([rows[(d,b,r,str(s),"CE")] for s in range(41,46)],axis=0)
            cells_expected = [d,b,r]+[f"{v:.2f}" for v in means]
            require("&".join(cells_expected) in cells, "source baseline")
            require("".join(cells_expected) in text, "PDF baseline")
        for d,b in itertools.product(["C10","C100"],["R18","MV2"]):
            diff = np.mean([rows[(d,b,'100',str(s),'LA')][1] -
                            rows[(d,b,'100',str(s),'CE')][1] for s in range(41,46)])
            value = f"{abs(diff):.2f}"
            require(value in pages[1] and value in "".join(pages[2:5]), "abstract effect")


def audit(root, data_only=False):
    rows = table(root)
    for c in (10,100):
        check_npz(root,c,rows)
    if not data_only:
        document(root, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--data-only", action="store_true")
    a = parser.parse_args()
    try:
        audit(a.directory, a.data_only)
    except (ValueError, OSError, KeyError, StopIteration, EOFError, RuntimeError) as exc:
        print("REJECT", type(exc).__name__, str(exc) if type(exc) is ValueError else "")
        raise SystemExit(2)
    print("OK 480 conditions, 4,800,000 predictions", "" if a.data_only else "and manuscript")
