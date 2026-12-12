"""Execute a single locked, public study. Use the thesis command in tools/workflow.py."""
from datetime import datetime, timezone
from importlib.metadata import version
import platform
import re
import shutil
import subprocess
import sys
import time
import pymupdf
import calibration
import compose
import findings
import learn
import profile_data
from corpus import CFG, HERE, LOCK, acquire, encode, load, save, sha
from pdf_audit import audit
from evaluation import artifacts, sensitivity

TOOLS = HERE.parent/"tools"


def check_sources(out):
    tex = "\n".join(p.read_text(encoding="utf8") for p in out.glob("*.tex"))
    bibliography = re.findall(r"\\bibitem\{([^}]+)\}", tex)
    citations = {v.strip() for key in re.findall(r"\\cite\{([^}]+)\}", tex) for v in key.split(",")}
    if len(bibliography) != len(set(bibliography)) or citations != set(bibliography):
        raise ValueError(f"引文键与书目不匹配 {citations ^ set(bibliography)}")
    return len(citations)


def compile_pdf(out):
    for iteration in range(1, 6):
        print("XeLaTeX", iteration, flush=True)
        result = subprocess.run(["xelatex", "-no-shell-escape", "-interaction=nonstopmode",
                                 "-halt-on-error", "main.tex"], cwd=out, stdout=subprocess.DEVNULL)
        log = (out/"main.log").read_text(encoding="utf8", errors="replace")
        if result.returncode:
            raise ValueError("XeLaTeX 编译失败，详见本次输出目录 main.log")
        if iteration >= 3 and not re.search("Rerun to get|undefined references|undefined citations", log):
            break
    issues = [s for s in log.splitlines() if re.search(
        r"Overfull \\[hv]box|Missing character:|undefined (references|citations)|"
        r"multiply defined|Rerun to get|on page .* undefined", s)]
    if issues:
        raise ValueError("检查 main.log\n"+"\n".join(issues[:8]))
    with pymupdf.open(out/"main.pdf") as document:
        report = audit(document, range(1, len(document)+1), 8)
        aux = (out/"main.aux").read_text(encoding="utf8")
        report["figures"] = aux.count(r"\newlabel{fig:")
        report["tables"] = aux.count(r"\newlabel{tab:")
        report["numbered_equations"] = len(re.findall(r"\{equation\.[^}]+\}", aux))
        report["passes"] = iteration
        report["small_text_pages"] = [r["page"] for r in report["pages"] if "small_text" in r["flags"]]
        report["han_characters"] = sum(len(re.findall("[一-鿿]", p.get_text())) for p in document)
        save(out/"audit.json", report)
        if report["invalid_internal_bookmarks"] or any(set(r["flags"])-{"small_text"} for r in report["pages"]):
            raise ValueError("页内异常或链接检查不通过，详见 audit.json")
    return {k:v for k,v in report.items() if k != "pages"}


def plan(out, init):
    init(out/"worksheet")
    for name in ["assets.json", "protocol.json", "requirements.txt"]:
        shutil.copyfile(HERE/name, out/name)
    desc = ["# "+CFG["title"], "", *["- "+q for q in CFG["questions"]], "",
            "主比较为 "+CFG["primary"]+"。同一轮共用支持集。若差值在不同轮次中方向相反，"
            "不得写成逐轮均优。分开计算分类和校准的标注量。事后对照仅解释已观察到的现象。",
            "", "预测记录在两份 NPZ，主比较逐条对齐结果在两个 pairs.csv。"
            "评审和正文入口分别为 review.md 和 main.tex。"]
    (out/"plan.md").write_text("\n".join(desc)+"\n", encoding="utf8")


def snapshot(out):
    sources = [p.relative_to(out).as_posix() for folder in (out, out/"gen") for p in folder.iterdir()
               if p.is_file() and p.suffix in {".json",".csv",".pdf",".tex",".md",".txt",".npz"}]
    for args in [["save","manifest.json",*sorted(sources)], ["check","manifest.json"]]:
        if subprocess.run([sys.executable, "-X", "utf8", str(TOOLS/"snapshot.py"), *args], cwd=out).returncode:
            raise ValueError("版本清单生成或校验失败")


def run(cache, out, init):
    if not shutil.which("xelatex"):
        raise ValueError("需要带 ctex、Fandol 和 TikZ 的 XeLaTeX 环境，见 study/README.md")
    if out.exists() or cache == out or out in cache.parents:
        raise ValueError("请指定未使用的新目录，且缓存不能放在输出目录内")
    out.mkdir(parents=True)
    t0 = time.perf_counter()
    inputs = [*HERE.glob("*.py"), *HERE.glob("*.json"), *HERE.glob("*.txt"),
              *(HERE/"manuscript").glob("*.tex"),
              *(HERE.parent/"evaluation"/n for n in ["artifacts.py","metrics.py","sensitivity.py"]),
              *(TOOLS/n for n in ["workflow.py","pdf_audit.py","snapshot.py","paired.py"])]
    packages = [l.split("==")[0] for l in (HERE/"requirements.txt").read_text().splitlines() if l]
    timings = {}
    started = datetime.now(timezone.utc).isoformat()
    code = {p.relative_to(HERE.parent).as_posix():sha(p) for p in sorted(inputs)}
    def stage(label, fn, *args):
        print(label, flush=True)
        start = time.perf_counter()
        value = fn(*args)
        timings[label] = round(time.perf_counter()-start, 3)
        return value
    stage("plan", plan, out, init)
    stage("assets", acquire, cache)
    for ds in CFG["datasets"]:
        stage("encode_or_load_"+ds, encode, load(cache, ds), cache)
    packs, rows = stage("classify_and_calibrate", learn.run, cache, out)
    stage("audit_splits", profile_data.run, cache, out)
    scores, extra = stage("paired_and_exploratory", findings.run, cache, out, packs, rows)
    cal = stage("calibration_figures", calibration.run, rows, out)
    stamp = dict(inputs={k:v[1] for k,v in LOCK.items()}, source_sha256=code)
    post = stage("sensitivity", sensitivity.analyze, cache, out, stamp)
    save(out/"sensitivity.json", post)
    compose.export(rows, out)
    stage("draft_review_and_revision", compose.review, out, scores, cal, packs, extra)
    compose.cover(scores, out/"gen")
    compose.abstract(scores, cal, out/"gen")
    for tex in (HERE/"manuscript").glob("*.tex"):
        shutil.copyfile(tex, out/tex.name)
    references = check_sources(out)
    gates = {}
    def validate(group):
        checks = artifacts.evaluate(out, group)
        gates[group] = checks
        save(out/"validation.json", gates)
        errors = artifacts.failures(checks)
        if errors:
            raise ValueError("评测未通过，详见 validation.json。" + "、".join(errors))
    for part in ("numbers","paper"):
        stage("validate_"+part, validate, part)
    pdf = stage("compile_and_audit", compile_pdf, out)
    stage("validate_pdf", validate, "pdf")
    if any(sha(HERE.parent/k) != v for k,v in code.items()):
        raise ValueError("运行期间源文件发生改动，请在稳定版本下重试")
    result = dict(protocol=CFG["id"], started_utc=started, seconds=timings,
                  elapsed_to_audit=round(time.perf_counter()-t0, 3),
                  python=platform.python_version(), system=platform.system(), machine=platform.machine(),
                  packages={n:version(n) for n in packages}, encoder_provider="CPUExecutionProvider",
                  xelatex=subprocess.check_output(["xelatex","--version"]).decode(errors="replace").splitlines()[0],
                  rows=len(rows), references=references, pdf=pdf, sha256=sha(out/"main.pdf"),
                  checks={k:len(v) for k,v in gates.items()}, **stamp)
    save(out/"run.json", result)
    snapshot(out)
    print(f"{pdf['total_pages']} 页，{len(rows)} 组结果。请查阅 {out/'main.pdf'}")
