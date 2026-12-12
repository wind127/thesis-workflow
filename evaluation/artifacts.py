"""Independent semantic checks for the fixed NLP example, without training or TeX."""
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import tempfile
import zipfile
import unicodedata

import pymupdf as pdf

ROOT = Path(__file__).resolve().parents[1]
SETS = ("CLINC150", "BANKING77")
METHODS = "WPCR"
SHOTS = (1, 2, 4, 8, 16)
PLOTS = {
    "accuracy": ("Support examples per class", "Accuracy (%)"),
    "cal-beta": ("Calibration per class", "Inverse temperature"),
    "cal-curves": ("Support per class", "Calibrated NLL"),
    "cal-reliability": ("Mean confidence", "Accuracy in bin"),
    "class-rank": ("Class percentile", "Recall change (pp)"),
    "draws": ("Draw seed", "Accuracy change (pp)"),
    "lengths": ("Tokens including special markers", "Cumulative share (%)"),
    "path": ("Ridge penalty", "Different predictions (%)"),
}


def load(file):
    return json.loads(file.read_text(encoding="utf8"))


def normalize(text):
    s = unicodedata.normalize("NFKC", text)
    s = s.replace("−", "-").replace("\\%", "%").replace("\\(", "").replace("\\)", "")
    return re.sub(r"\s+", "", s)


def contains(text, fragment):
    return normalize(fragment) in normalize(text)


def series(folder):
    with (folder/"metrics.csv").open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle, strict=True))
    unique = {(r["dataset"], int(r["k"]), r["method"], int(r["seed"])) for r in rows}
    expected = {(d,k,m,s) for d in SETS for k in SHOTS for m in METHODS for s in range(127,137)}
    if len(rows) != len(expected) or unique != expected:
        raise ValueError("运行键重复或缺失")
    groups = {}
    for r in rows:
        a = float(r["accuracy"])
        f = float(r["macro_f1"])
        n = float(r["cal_nll"])
        if not (0 <= a <= 1 and 0 <= f <= 1 and math.isfinite(n) and n >= 0):
            raise ValueError("指标范围无效")
        groups.setdefault((r["dataset"],int(r["k"]),r["method"]), []).append(r)
    return groups


def claims(s, cal):
    def acc(method):
        return [s[d]["4"][method]["mean"] for d in SETS]
    p,q = acc("P")
    r,t = acc("R")
    a,b = (cal[d]["4"]["P"]["raw"]["nll"] for d in SETS)
    c,e = (cal[d]["4"]["P"]["cal"]["nll"] for d in SETS)
    items = {
        "zh_accuracy": ("gen/abstract", f"平均准确率分别为{p:.2f}%和{q:.2f}%，岭回归分别为{r:.2f}%和{t:.2f}%"),
        "en_accuracy": ("gen/abstract", f"mean accuracies of {p:.2f}% and {q:.2f}%, compared with {r:.2f}% and {t:.2f}%"),
        "zh_nll": ("gen/abstract", f"从{a:.3f}和{b:.3f}降至{c:.3f}和{e:.3f}"),
        "en_nll": ("gen/abstract", f"falls from {a:.3f} and {b:.3f} under a unit-scale softmax to {c:.3f} and {e:.3f}"),
        "zh_budget": ("gen/abstract", "每类另取十条校准记录"),
        "en_budget": ("gen/abstract", "ten additional labeled examples per class"),
        "conclusion": ("discussion", f"分别得到{p:.2f}%和{q:.2f}%的平均准确率，固定惩罚的岭回归对应结果为{r:.2f}%和{t:.2f}%"),
    }
    for ds in SETS:
        z = s[ds]["4"]
        paired = z["R"]["paired"]
        items["paired_"+ds] = ("gen/paired-note", f"{ds}上，P与R的十轮平均准确率分别为"
            f"{z['P']['mean']:.2f}%和{z['R']['mean']:.2f}%，R减P为{paired['delta']:+.2f}个百分点，"
            f"差值的样本标准差为{paired['sd']:.2f}个百分点")
    return items


def extra_claims(data):
    left, right = [data["datasets"][ds] for ds in SETS]
    fixed = [row["p_on_full_test"]["fixed_sqrt_d"]["nll"] for row in (left,right)]
    a,b = left["token_id_exclusion"], right["token_id_exclusion"]
    return {
        "scale": ("calibration",f"NLL 即降至 {fixed[0]:.3f} 和 {fixed[1]:.3f}"),
        "exclusions": ("sensitivity",f"两组语料分别排除 {a['excluded_union']} 行和 {b['excluded_union']} 行"),
        "retained": ("sensitivity",f"分别为 {b['p_accuracy_pct']:.2f}% 和 {b['r_accuracy_pct']:.2f}%"),
    }


def rows(folder, name):
    text = (folder/"gen"/(name+".tex")).read_text(encoding="utf8")
    return [[c.strip() for c in line.split(r"\\")[0].split("&")]
            for line in text.splitlines() if "&" in line and r"\\" in line][1:]


def tables(folder, s, cal):
    expected = {"accuracy":[], "fscore":[], "moves":[], "cal-main":[]}
    for d, short in zip(SETS, ("CL","BA")):
        for k in SHOTS:
            z = s[d][str(k)]
            first = [d if k == 1 else "", str(k)]
            expected["accuracy"].append(first+[f"{z[m]['mean']:.2f} $\\pm$ {z[m]['sd']:.2f}" for m in METHODS])
            expected["fscore"].append(first+[f"{z[m]['f1']:.2f}" for m in METHODS])
        for m in "CR":
            u = s[d]["4"][m]["paired"]
            expected["moves"].append([d,m]+[str(u[k]) for k in ("tie_right","gain","loss","tie_wrong")]
                                     +[f"{u['delta']:+.2f}"])
        for m in METHODS:
            a,b = cal[d]["4"][m]["raw"], cal[d]["4"][m]["cal"]
            expected["cal-main"].append([short,m,f"{b['accuracy']*100:.2f}",f"{b['beta']:.2f}",
                 f"{a['nll']:.3f}",f"{b['nll']:.3f}",f"{a['brier']:.3f}",f"{b['brier']:.3f}"])
    return {"table_"+name: "" if rows(folder, name) == target else f"{name} 数据行、方法顺序或显示精度不一致"
            for name,target in expected.items()}


def curve_error(page, s):
    """Read the actual vector paths, anchored to labelled grid lines in PDF points."""
    colors = {"69768A":"W", "007B72":"P", "B14F2E":"C", "58468D":"R"}
    lines, grids, seen = [], [], set()
    words = page.get_text("words")
    for path in page.get_drawings():
        seg = path["items"]
        if not seg or not all(x[0]=="l" for x in seg):
            continue
        if len(seg)==1 and 120 < path["rect"].width < 225 and path["rect"].height < .01:
            grids.append(path["rect"])
        if len(seg)==4 and path["rect"].width>115 and path["color"]:
            rgb = "".join(f"{round(v*255):02X}" for v in path["color"])
            if rgb in colors:
                lines.append((colors[rgb], [seg[0][1]]+[a[2] for a in seg]))
    errors = []
    for method, pts in lines:
        x = pts[0].x
        ds = SETS[int(x>page.rect.width/2)]
        ticks = {}
        for box in grids:
            if not box.x0 < x < box.x1:
                continue
            for left,top,right,bottom,word,*_ in words:
                if word.isdecimal() and 0 < box.x0-right < 16 and abs((top+bottom)/2-box.y0)<1:
                    ticks[int(word)] = box.y0
        if set(ticks)!=set(range(20,91,10)):
            return math.inf
        for k,pt in zip(SHOTS,pts):
            if not any(w[4]==str(k) and abs((w[0]+w[2])/2-pt.x)<1 and
                       0 < w[1]-ticks[20]<26 for w in words):
                return math.inf
            observed = 20+70*(pt.y-ticks[20])/(ticks[90]-ticks[20])
            errors.append(abs(observed-s[ds][str(k)][method]["mean"]))
            seen.add((ds,k,method))
    return max(errors) if len(errors)==len(seen)==40 else math.inf


def check_paper(folder, s, cal, extra):
    out = {}
    def test(name, ok, message):
        out[name] = "" if ok else message
    texts = {p.relative_to(folder).with_suffix("").as_posix():p.read_text("utf8")
             for base in (folder,folder/"gen") for p in base.glob("*.tex")}
    for name, (file, expected) in (claims(s, cal) | extra_claims(extra)).items():
        # Blank lines and comments are harmless but commented-out claims do not count.
        content = re.sub(r"(?m)(?<!\\)%.*$", "", texts[file])
        test("source_"+name, contains(content,expected), file+" 的定量表述或条件不符")
    full = "\n".join(re.sub(r"(?m)(?<!\\)%.*$", "", text) for text in texts.values())
    citations = {k.strip() for match in re.findall(r"\\cite\{([^}]+)\}",full) for k in match.split(",")}
    keys = re.findall(r"\\bibitem\{([^}]+)\}",full)
    urls = re.findall(r"\\url\{(https://[^}]+)\}", texts["refs"])
    test("bibliography", len(keys)==len(set(keys))==len(set(urls))==len(urls)==43
         and set(keys)==citations, "引文键、独立书目与来源地址不对应")
    labels = re.findall(r"\\label\{([^}#]+)\}",full)
    inputs = [f.removesuffix(".tex") for f in re.findall(r"\\input\{([^}#]+)\}", full)]
    targets = set(re.findall(r"\\(?:eq)?ref\{([^}]+)\}",full))
    for kind,key in re.findall(r"\\m(table|figure)\{([^}]+)\}",full):
        labels.append(("tab:" if kind=="table" else "fig:")+key)
        if kind=="table":
            inputs.append("gen/"+key)
    figs = [l for l in labels if l.startswith("fig:")]
    tabs = [l for l in labels if l.startswith("tab:")]
    test("crossrefs", len(labels)==len(set(labels)) and targets <= set(labels)
         and set(tabs+figs)<=targets and len(figs)==12 and len(tabs)==29,
         "交叉引用缺失、重名或有图表未被正文引用")
    test("inputs", set(inputs)<=texts.keys() and set(texts)-{"main"}<=set(inputs),
         "TeX 文件缺失或未接入主文件")
    out.update(tables(folder,s,cal))
    for key, phrases in PLOTS.items():
        with pdf.open(folder/"gen"/(key+".pdf")) as doc:
            page = doc[0]
            text = page.get_text()
            test("plot_"+key,len(doc)==1 and all(contains(text,w) for w in SETS+phrases),
                 key+" 图的轴或数据集标识不符")
            if key=="accuracy":
                test("vector_source",curve_error(page,s)<.02,"原始学习曲线的 40 个点与均值不符")
    return out


def check_pdf(path, s, cal, extra, *, exact=False):
    from tools.pdf_audit import audit
    out = {}
    with pdf.open(path) as doc:
        a = audit(doc,range(1,len(doc)+1),8)
        texts = [p.get_text() for p in doc]
        toc = [(name,number) for level,name,number in doc.get_toc() if level==1]
        out["layout"] = ("空白、文字层、占位、书签或内部链接异常" if
            a["invalid_internal_bookmarks"] or any(set(r["flags"])-{"small_text"} for r in a["pages"]) else "")
        out["structure"] = "" if (len(toc)==13 and len(doc)>3 and
            (not exact or len(doc)==85) and [n for _,n in toc]==sorted(set(n for _,n in toc))
            and all(0<n<=len(doc) and contains(texts[n-1],name) for name,n in toc)) else "章级书签与页标题或交付页数不符"
        content = "\n".join(texts)
        for key,(name,value) in (claims(s,cal) | extra_claims(extra)).items():
            region = content
            if name=="gen/abstract":
                region = texts[1] if key.startswith("zh") else texts[2]
            out["pdf_"+key] = "" if contains(region,value) else "编译稿中的关键数字或条件不符"
        anchor = [i for i,t in enumerate(texts) if all(contains(t,u) for u in PLOTS["accuracy"])]
        out["vector_final"] = "" if len(anchor)==1 and curve_error(doc[anchor[0]],s)<.02 else "正文学习曲线偏离汇总"
        out["figure_axes"] = "" if all(any(all(contains(t,v) for v in terms) for t in texts)
                                       for terms in PLOTS.values()) else "成稿缺图或图轴标识不符"
        out["page_density"] = "" if min(len(normalize(t)) for t in texts[1:])>=160 else "超短页需复核"
        out["duplicate_page"] = "" if len({normalize(t)[:-4] for t in texts})==len(texts) else "重复整页"
    return out


def evaluate(folder, group, *, exact=False):
    if group=="numbers":
        from evaluation.metrics import audit
        return audit(folder)
    s = load(folder/"scores.json")
    cal = load(folder/"calibration.json")
    extra = load(folder/"sensitivity.json")
    if group=="paper":
        return check_paper(folder,s,cal,extra)
    if group=="pdf":
        return check_pdf(folder/"main.pdf",s,cal,extra,exact=exact)
    raise ValueError("unknown group")


def failures(checks):
    return {k:v for k,v in checks.items() if v}


def summary_checks(base):
    s, cal = load(base/"scores.json"), load(base/"calibration.json")
    groups = series(base)
    discrepancies = []
    for (d,k,m),group in groups.items():
        z = s[d][str(k)][m]
        acc = [float(r["accuracy"])*100 for r in group]
        pairs = [(statistics.mean(acc),z["mean"]), (statistics.stdev(acc),z["sd"]),
                 (statistics.mean(float(r["macro_f1"])*100 for r in group), z["f1"])]
        for phase in ("raw","cal"):
            for field in ("nll","brier","confidence","ece"):
                pairs.append((statistics.mean(float(r[phase+"_"+field]) for r in group),
                              cal[d][str(k)][m][phase][field]))
        for observed, reported in pairs:
            if not math.isclose(observed,reported,rel_tol=0,abs_tol=1e-6):
                discrepancies.append((d,k,m))
    return {"public_means": "" if not discrepancies else "公开 CSV 与汇总记录有差异"}


def release(show):
    checks = summary_checks(show)
    checks["pdf_hash"] = "" if hashlib.sha256((show/"thesis.pdf").read_bytes()).hexdigest()==load(show/"run.json")["sha256"] else "PDF 摘要不符"
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(show/"latex-source.zip") as bundle:
        dest = Path(tmp)
        names = bundle.namelist()
        if (len(set(names))!=len(names) or sum(i.file_size for i in bundle.infolist())>12_000_000
                or any(not re.fullmatch(r"(?:gen/)?[a-z0-9-]+\.(?:tex|pdf)|README\.md|LICENSE",name)
                       or name.split("/")[-1].split(".")[0].lower() in {"con","nul","aux","prn"}
                       for name in names)):
            raise ValueError("源码包结构异常")
        (dest/"gen").mkdir()
        for name in names:
            (dest/name).write_bytes(bundle.read(name))
        src = ROOT/"study/manuscript"
        checks["bundle"] = "" if (len(names)==45 and all((dest/p.name).read_text("utf8")==p.read_text("utf8")
                                 for p in src.glob("*.tex"))) else "源码包与分章源文件不一致"
        s,cal = load(show/"scores.json"),load(show/"calibration.json")
        extra = load(show/"sensitivity.json")
        checks.update(check_paper(dest,s,cal,extra))
        checks.update(check_pdf(show/"thesis.pdf",s,cal,extra,exact=True))
    return checks
