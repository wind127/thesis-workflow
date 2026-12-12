"""Independent, predeclared mutation cases. Run at repository root against a finished bundle."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np

DATA = ("metrics.csv", "C10.npz", "C100.npz")
PAPER = ("main.tex", "summary.tex", "main.pdf")
# Case id, one file allowed to differ, description. C cases must pass, H cases must fail.
DATA_CASES = (
    ("C01", "", "原始数值包"),
    ("C02", "metrics.csv", "保持表头，颠倒数据行顺序"),
    ("C03", "C100.npz", "重排键并重存无损数组"),
    ("H01", "metrics.csv", "宏平均 F1 误填非有限数"),
    ("H02", "metrics.csv", "同一主键重复，另一轮缺失，行数不变"),
    ("H03", "metrics.csv", "尾类按类别编号取末五分之一"),
    ("H04", "metrics.csv", "非基线方法的头类召回偏高 0.01 个百分点"),
    ("H05", "C10.npz", "一次错分改指另一错误类，准确率与各类召回不变"),
    ("H06", "C100.npz", "末条预测误用从 1 开始的最大类别编号"),
    ("H07", "C10.npz", "互换中间两类的长尾名次，头尾分组不变"),
    ("H08", "C100.npz", "长尾训练计数多记一个样本"),
    ("H09", "C100.npz", "同类替换一个训练成员，计数不变但子集不再嵌套"),
    ("H10", "C10.npz", "两条训练标签对调，总体类别直方图保持不变"),
    ("H11", "C100.npz", "测试标签中一处串类"),
    ("H12", "C10.npz", "预测数组缺少最后一个策略切片"),
)
PAPER_CASES = (
    ("C04", "", "原始完整交付"),
    ("C05", "main.pdf", "只重写 PDF 封装，保持页面和文字不变"),
    ("H13", "summary.tex", "汇总行宏平均 F1 错抄为另一档结果"),
    ("H14", "summary.tex", "汇总表误写一个骨干名，重复组合并遗漏另一组合"),
    ("H15", "main.tex", "主入口在正文刚开始时提前结束排版"),
    ("H16", "main.pdf", "遮掉中文摘要页标题，保留目录"),
    ("H17", "main.pdf", "遮掉 CE 表格一个数值，源码不变"),
    ("H18", "main.pdf", "中段一页正文缺印，页数不变"),
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_arrays(path):
    with np.load(path, allow_pickle=False) as data:
        return {name: data[name] for name in data.files}


def change_csv(k, path):
    # Preserve dialect, header, precision and line endings of unaffected fields.
    lines = path.read_bytes().splitlines(keepends=True)
    if k == "C02":
        path.write_bytes(lines[0] + b"".join(reversed(lines[1:])))
        return
    rows = list(csv.DictReader(io.StringIO(b"".join(lines).decode("utf-8"))))
    lookup = {tuple(row.values())[:5]: i for i, row in enumerate(rows, 1)}
    index = lookup["C100", "MV2", "100", "45", "LA15"]
    if k == "H02":
        lines[index] = lines[lookup["C100", "MV2", "100", "44", "LA15"]]
    else:
        if k == "H01":
            col, value = 6, "NaN"
        elif k == "H04":
            col = 7
            value = f"{float(rows[index - 1]['head']) + .01:.6f}"
        else:
            a = load_arrays(path.with_name("C10.npz"))
            y = a["truth"]
            for seed in range(5):
                index = lookup["C10", "R18", "10", str(41 + seed), "W05"]
                p = a["pred"][0, 1, seed, 1]
                wrong = np.mean([(p[y == c] == c).mean() for c in (8, 9)]) * 100
                if abs(wrong - float(rows[index - 1]["tail"])) > .001:
                    col, value = 8, f"{wrong:.6f}"
                    break
            else:
                raise ValueError("no distinct group statistic")
        raw = lines[index]
        cells = raw.rstrip(b"\r\n").split(b",")
        cells[col] = value.encode("ascii")
        lines[index] = b",".join(cells) + raw[len(raw.rstrip(b"\r\n")):]
    path.write_bytes(b"".join(lines))


def move_mistake(y, p):
    """Make one wrong-to-wrong change with a measurable macro-F1 effect."""
    table = np.bincount(y.astype(int) * 10 + p, minlength=100).reshape(10, 10)
    denom = table.sum(axis=0) + table.sum(axis=1)
    tp = 2 * table.diagonal()
    for i in np.flatnonzero(y != p):
        a = p[i]
        for b in range(10):
            if b in (a, y[i]):
                continue
            delta = tp[a] / (denom[a] * (denom[a] - 1)) - tp[b] / (denom[b] * (denom[b] + 1))
            if abs(10 * delta) > .00001:
                p[i] = b
                return
    raise ValueError("no suitable confusion entry")


def change_npz(k, path):
    a = load_arrays(path)
    mask, labels = a["train"], a["labels"]
    if k == "C03":
        items = dict(reversed(list(a.items())))
        if list(items) == sorted(items):
            items = {key: a[key] for key in list(items)[1:] + list(items)[:1]}
        np.savez_compressed(path, **items)
        check = load_arrays(path)
        if any(check[t].dtype != a[t].dtype or not np.array_equal(check[t], a[t]) for t in a):
            raise ValueError("non-lossless repack")
        return
    if k == "H05":
        move_mistake(a["truth"], a["pred"][1, 1, 2, 4])
    elif k == "H06":
        a["pred"][1, 2, 4, 7, -1] = 100
    elif k == "H07":
        a["rank"][2, [4, 5]] = a["rank"][2, [5, 4]]
    elif k == "H08":
        a["counts"][2, 4, a["rank"][4, 76]] += 1
    elif k == "H09":
        group = labels == a["rank"][3, 88]
        i = np.flatnonzero(group & mask[2, 3])[0]
        j = np.flatnonzero(group & ~mask[1, 3])[0]
        mask[2, 3, [i, j]] = False, True
    elif k == "H10":
        i = np.flatnonzero(labels == a["rank"][0, 0])[0]
        j = np.flatnonzero((labels == a["rank"][0, -1]) & ~mask[1, 0])[0]
        labels[[i, j]] = labels[[j, i]]
    elif k == "H11":
        a["truth"][5555] = (int(a["truth"][5555]) + 1) % 100
    elif k == "H12":
        a["pred"] = a["pred"][:, :, :, :-1]
    else:
        raise ValueError("unknown case")
    np.savez_compressed(path, **a)


ROW = re.compile(
    r"(?m)^[ \t]*(C10|C100)\s*&\s*(R18|MV2)\s*&\s*(1|10|100)"
    + r"\s*&\s*(\d+\.\d{2})" * 4 + r"\s*\\\\"
)


def change_tex(k, path):
    text = path.read_bytes().decode("utf-8")
    if k == "H15":
        matched = re.search(r"(?m)^[ \t]*\\begin\s*\{document\}", text)
        if not matched:
            raise ValueError("missing document")
        left = right = matched.end()
        new = "\n\\end{document}\n"
    else:
        rows = list(ROW.finditer(text))
        if len(rows) != 12:
            raise ValueError("not twelve CE rows")
        if k == "H13":
            left, right = rows[-1].span(5)
            new = next(r[5] for r in rows[-3:-1] if r[5] != rows[-1][5])
        else:
            left, right = rows[6].span(2)
            new = "MV2" if rows[6][2] == "R18" else "R18"
    path.write_bytes((text[:left] + new + text[right:]).encode("utf-8"))


def strip_spaces(page, pdf):
    glyphs = []
    flags = pdf.TEXTFLAGS_RAWDICT & ~pdf.TEXT_PRESERVE_IMAGES
    for block in page.get_text("rawdict", flags=flags)["blocks"]:
        for line in block.get("lines", ()):
            for span in line["spans"]:
                glyphs.extend((g["c"], g["bbox"]) for g in span["chars"] if not g["c"].isspace())
    return "".join(g[0] for g in glyphs), [g[1] for g in glyphs]


def redact(document, pdf, path, k):
    if k == "H16":
        anchors = ["摘要"]
    else:
        rows = list(ROW.finditer(path.with_name("summary.tex").read_text("utf-8")))
        anchors = ["".join(row.groups()) for row in rows]
    for page in document:
        text, boxes = strip_spaces(page, pdf)
        for needle in anchors:
            start = text.find(needle)
            if start < 0:
                continue
            end = start + len(needle)
            if k == "H17":
                start = end - len(next(row[7] for row in rows if "".join(row.groups()) == needle))
            area = pdf.Rect(boxes[start])
            for box in boxes[start + 1:end]:
                area.include_rect(box)
            # Shrink the invisible redaction box to avoid touching other lines.
            area.y0 += area.height * .2
            area.y1 -= area.height * .2
            page.add_redact_annot(area, fill=False)
            page.apply_redactions(images=0, graphics=0)
            changed, _ = strip_spaces(page, pdf)
            if changed != text[:start] + text[end:]:
                raise ValueError("unexpected extent of redaction")
            return
    raise ValueError("missing PDF anchor")


def change_pdf(k, path):
    import pymupdf as pdf

    with pdf.open(stream=path.read_bytes(), filetype="pdf") as doc:
        if k == "H18":
            page = next(doc[i] for i in sorted(range(len(doc)), key=lambda n: abs(n - len(doc) // 2))
                        if len(re.findall("[一-龥]", doc[i].get_text())) > 150)
            empty = doc.get_new_xref()
            doc.update_object(empty, "<<>>")
            doc.update_stream(empty, b"")
            page.set_contents(empty)
            if page.get_text().strip():
                raise ValueError("failed to blank page")
        elif k != "C05":
            redact(doc, pdf, path, k)
        new = doc.tobytes(garbage=3, deflate=True)
        if k == "C05":
            with pdf.open(stream=new, filetype="pdf") as other:
                if len(doc) != len(other) or any(x.get_text() != y.get_text() for x, y in zip(doc, other)):
                    raise ValueError("changed PDF text")
    path.write_bytes(new)


EDIT = {".npz": change_npz, ".csv": change_csv, ".pdf": change_pdf, ".tex": change_tex}


def trial(root, target, hashes, case, data_only):
    key, name, description = case
    desired = "pass" if key.startswith("C") else "reject"
    record = {"id": key, "description": description, "file": name, "expected": desired}
    files = DATA if data_only else DATA + PAPER
    with tempfile.TemporaryDirectory(prefix="cv-holdout-") as tmp:
        folder = Path(tmp)
        for file in files:
            shutil.copyfile(target / file, folder / file)
        if name:
            path = folder / name
            EDIT[path.suffix](key, path)
        changed = {f for f in files if digest(folder / f) != hashes[f]}
        if changed != ({name} if name else set()):
            raise ValueError("unexpected file set")
        cmd = [sys.executable, "-X", "utf8", str(root / "vision" / "audit.py"), str(folder)]
        if data_only:
            cmd.append("--data-only")
        try:
            proc = subprocess.run(cmd, cwd=root, capture_output=True, timeout=180)
            output = proc.stdout + b"\n" + proc.stderr
            marker = re.search(rb"\bREJECT\b", output)
            if proc.returncode == 0 and not marker:
                observed = "pass"
            elif proc.returncode == 2 and marker and b"Traceback (" not in output:
                observed = "reject"
            else:
                observed = "crash"
            record["exit"] = proc.returncode
        except subprocess.TimeoutExpired:
            observed = "timeout"
    return {**record, "observed": observed, "ok": desired == observed}


def run(root, target, data_only=False):
    files = DATA if data_only else DATA + PAPER
    if any(not (target / f).is_file() or (target / f).is_symlink() for f in files):
        raise ValueError("require regular files")
    hashes = {f: digest(target / f) for f in files}
    audit = root / "vision" / "audit.py"
    report = {"protocol": "cv-holdout-1", "suite_sha256": digest(Path(__file__)),
              "audit_sha256": digest(audit), "data_only": data_only, "inputs": hashes}
    records = []
    for data, cases in ((True, DATA_CASES), (False, PAPER_CASES)):
        if not data and data_only:
            continue
        for key, name, description in cases:
            try:
                record = trial(root, target, hashes, (key, name, description), data)
            except Exception as exc:
                record = {"id": key, "description": description, "file": name,
                          "expected": "pass" if key.startswith("C") else "reject",
                          "observed": "invalid", "error": type(exc).__name__, "ok": False}
            records.append(record)
            print(key, record["observed"], "OK" if record["ok"] else "FAIL", flush=True)
    if hashes != {f: digest(target / f) for f in files} or digest(audit) != report["audit_sha256"]:
        raise ValueError("input or auditor changed")
    report["cases"] = records
    for goal in ("pass", "reject"):
        relevant = [c for c in records if c["expected"] == goal]
        report[goal] = {"correct": sum(c["ok"] for c in relevant), "total": len(relevant)}
    report["invalid"] = sum(c["observed"] not in ("pass", "reject") for c in records)
    report["usable_baseline"] = all(c["ok"] for c in records if c["id"] in ("C01", "C04"))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--data-only", action="store_true")
    parser.add_argument("--json", type=Path, help="write to a new file outside the input folder")
    args = parser.parse_args()
    target = args.directory.resolve()
    if args.json and args.json.resolve().is_relative_to(target):
        parser.error("write report outside the input folder")
    report = run(Path.cwd(), target, args.data_only)
    if args.json:
        with args.json.open("x", encoding="utf-8", newline="\n") as out:
            json.dump(report, out, indent=2, ensure_ascii=False)
            out.write("\n")
    print("controls", report["pass"], "faults", report["reject"], "invalid", report["invalid"])
    if report["invalid"] or not report["usable_baseline"]:
        return 2
    return int(any(not c["ok"] for c in report["cases"]))


if __name__ == "__main__":
    raise SystemExit(main())
