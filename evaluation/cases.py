"""Single changes made to temporary copies only. A missing fixture is an error."""
import json
from pathlib import Path
import re
import shutil
import tempfile

import numpy as np
import pymupdf as pdf


# id, affected component, expected behavior, description
CASES = [
    ("copy", "paper", "clean", "原稿与图表原样复制"),
    ("spaces", "paper", "clean", "摘要添加无语义空白"),
    ("note", "paper", "clean", "讨论章加入编辑注释"),
    ("format", "numbers", "clean", "汇总 JSON 改缩进"),
    ("prose", "paper", "clean", "修改非定量句的措辞"),
    ("pdf_clean", "pdf", "clean", "保留已编译的原 PDF"),
    ("split", "numbers", "fault", "一个支持位置换成测试记录"),
    ("prediction", "numbers", "fault", "替换一项预测类别"),
    ("duplicate", "numbers", "fault", "CSV 末行替换为首行，保持总行数"),
    ("macro", "numbers", "fault", "单次宏平均 F1 抄高"),
    ("mass", "numbers", "fault", "改变一箱置信度总和"),
    ("calibration", "numbers", "fault", "修改一个非主设置的汇总 ECE"),
    ("pair", "numbers", "fault", "更改一组四格表的单侧正确数"),
    ("budget", "paper", "fault", "中文摘要少计独立校准标签"),
    ("english", "paper", "fault", "英文摘要一处准确率误写"),
    ("conclusion", "paper", "fault", "总结中另一个数据集的均值抄错"),
    ("signed", "paper", "fault", "配对结果段丢失效应负号"),
    ("mean", "paper", "fault", "准确率表的非主预算均值抄错"),
    ("dispersion", "paper", "fault", "表中标准差错位"),
    ("f1_table", "paper", "fault", "F1 表的一项结果抄错"),
    ("count", "paper", "fault", "配对表一项新增错误数抄错"),
    ("nll", "paper", "fault", "校准表的一项损失错误"),
    ("plot", "paper", "fault", "学习曲线中一个点偏移，坐标文字不变"),
    ("swapped", "paper", "fault", "用另一张合法的矢量图替换可靠性图"),
    ("citation", "paper", "fault", "破坏一处文献引用键"),
    ("dangling", "paper", "fault", "使一处跨章引用失去目标"),
    ("empty", "pdf", "fault", "向 PDF 追加空白页"),
    ("omission", "pdf", "fault", "删除正文页，保留其余可读页面"),
    ("pdf_value", "pdf", "fault", "涂去发布 PDF 中文摘要中的主结果"),
]


def mutate(folder, name):
    def edit(file, transform):
        path = folder/file
        before = path.read_text(encoding="utf8")
        after = transform(before)
        if before == after:
            raise RuntimeError("未命中测试样例 "+name)
        path.write_text(after, encoding="utf8")

    def change_json(file, op):
        def transform(src):
            data = json.loads(src)
            op(data)
            return json.dumps(data, ensure_ascii=False, separators=(",",":"))
        edit(file+".json", transform)

    if name in {"copy", "pdf_clean"}:
        return
    if name in {"split", "prediction"}:
        file = folder/"CLINC150.npz"
        with np.load(file, allow_pickle=False) as reader:
            arrays = dict(reader)
        if name == "split":
            arrays["support"][0,0,0] = arrays["test"][0]
        else:
            arrays["pred"][0,0,0,0] = (int(arrays["pred"][0,0,0,0])+1) % 150
        np.savez_compressed(file, **arrays)
    elif name == "format":
        change_json("scores", lambda _: None)
    elif name == "duplicate":
        edit("metrics.csv", lambda s: "\n".join(s.splitlines()[:-1]+[s.splitlines()[1]])+"\n")
    elif name == "macro":
        change_json("metrics", lambda r: r[0].update(f1=r[0]["f1"]+.03))
    elif name == "mass":
        def modify(rows):
            box = rows[9]["cal"]["bins"]
            box["mass"][int(np.argmax(box["size"]))] += 3
        change_json("metrics", modify)
    elif name == "calibration":
        change_json("calibration", lambda r: r["BANKING77"]["8"]["W"]["cal"].update(ece=.6))
    elif name == "pair":
        change_json("paired", lambda r: r["CLINC150"]["groups"].update(b=2326))
    elif name == "swapped":
        shutil.copyfile(folder/"gen/cal-beta.pdf", folder/"gen/cal-reliability.pdf")
    elif name == "plot":
        path = folder/"gen/accuracy.pdf"
        with pdf.open(path) as doc:
            stream, = doc[0].get_contents()
            src = doc.xref_stream(stream)
            # First five-point path; move only its first y coordinate by 8 pt.
            num = rb"[-0-9.]+"
            expr = rb"("+num+rb" )("+num+rb")( m\s+(?:"+num+rb" "+num+rb" l\s+){4}S)"
            def shifted(m):
                return m[1]+str(float(m[2])+8).encode()+m[3]
            data, n = re.subn(expr, shifted, src, count=1)
            if not n:
                raise RuntimeError("缺少五点折线")
            doc.update_stream(stream, data)
            updated = doc.tobytes()
        path.write_bytes(updated)
    elif name in {"empty","omission","pdf_value"}:
        path = folder/"main.pdf"
        with pdf.open(path) as doc:
            if name == "empty":
                doc.new_page()
            elif name == "omission":
                doc.delete_page(10)
            else:
                page = doc[1]
                rect, = page.search_for("84.45")
                page.add_redact_annot(rect)
                page.apply_redactions()
            updated = doc.tobytes()
        path.write_bytes(updated)
    else:
        rules = {
            "spaces": ("gen/abstract", "84.45", "  84.45"),
            "note": ("discussion", r"\label{ch:discussion}", "\\label{ch:discussion}\n% 编辑批次 2"),
            "prose": ("discussion", "读出方式", "读出规则"),
            "budget": ("gen/abstract", "每类另取十条", "每类另取五条"),
            "english": ("gen/abstract", "of 84.45", "of 87.45"),
            "conclusion": ("discussion", "74.16", "74.61"),
            "signed": ("gen/paired-note", "-3.25", "+3.25"),
            "mean": ("gen/accuracy", "66.19", "66.91"),
            "dispersion": ("gen/accuracy", "1.59", "1.95"),
            "f1_table": ("gen/fscore", "73.75", "73.57"),
            "count": ("gen/moves", "2336", "2337"),
            "nll": ("gen/cal-main", "0.927", "0.972"),
            "citation": ("refs", r"\bibitem{clinc}", r"\bibitem{testMissing}"),
            "dangling": ("calibration", r"\ref{ch:results}", r"\ref{ch:gone}"),
        }
        file, old, new = rules[name]
        edit(file+".tex", lambda src: src.replace(old, new, 1))


def benchmark(source: Path, check):
    results = []
    files = [p for sub in (source, source/"gen") for p in sub.iterdir()
             if p.is_file() and not p.is_symlink() and p.suffix in {".tex",".json",".pdf",".npz",".csv"}]
    for name, module, kind, description in CASES:
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            (root/"gen").mkdir()
            for path in files:
                shutil.copyfile(path, root/path.relative_to(source))
            mutate(root, name)
            failures = check(root, module)
            results.append(dict(id=name, component=module, kind=kind, detail=description,
                                passed=(bool(failures) == (kind=="fault")), signals=sorted(failures)))
    return results
