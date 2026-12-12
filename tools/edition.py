"""Rebuild or audit the two revised manuscripts against immutable public data."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
EDITIONS = ROOT / "editions"
BOOKS = ("study", "vision")


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def members(book):
    base = ROOT / book / "showcase" / "latex-source.zip"
    with ZipFile(base) as z:
        names = z.namelist()
        require(len(set(names)) == len(names) and all(
            re.fullmatch(r"(?:gen/)?[\w-]+\.(?:pdf|tex)|README\.md|LICENSE", n) for n in names
        ), "原排版包成员异常")
        parts = {n: z.read(n) for n in names}
    overlay = EDITIONS / book / "manuscript"
    for src in sorted(overlay.rglob("*.tex")):
        name = src.relative_to(overlay).as_posix()
        require(name in parts and not src.is_symlink(), "修订章节没有原文对应项")
        parts[name] = src.read_text("utf8").encode()
    signature = { "study": (b"OPEN STUDY\\quad 1.0", b"OPEN STUDY\\quad II"),
                  "vision": (b"{2026.12};", b"{REVISED\\quad 2026.12};") }
    old, new = signature[book]
    require(parts["main.tex"].count(old)==1,"请核对封面版本")
    parts["main.tex"] = parts["main.tex"].replace(old,new)
    parts["LICENSE"] = (ROOT/"LICENSE").read_bytes()
    parts["README.md"] = (
        "# 中文论文写作修订示范\n\n"
        "本文沿用原实验记录，供学习写作与核对结果。AI 辅助编写，未经学位评审。"
        "在含 Fandol、ctex、TikZ 的 TeX Live 中进入本目录，"
        "执行三遍 `xelatex -no-shell-escape -halt-on-error main.tex`。\n\n"
        "章节、原实验和复核命令见 [项目说明](https://github.com/wind127/thesis-workflow/tree/main/editions)。"
        "项目原创内容采用随附的 MIT 许可。引用材料适用原有条款。\n"
    ).encode()
    return parts


def populate(folder, parts):
    for name, content in parts.items():
        target = folder/name
        target.parent.mkdir(exist_ok=True, parents=True)
        with target.open("xb") as f:
            f.write(content)


def build(book, dest):
    parts = members(book)
    dest.mkdir(parents=True, exist_ok=False)
    with ZipFile(dest/"latex-source.zip","x") as z:
        for name, content in parts.items():
            meta = ZipInfo(name, (2026,12,12,0,0,0))
            meta.create_system = 3
            meta.external_attr = 0o100644 << 16
            z.writestr(meta, content, compress_type=ZIP_DEFLATED, compresslevel=9)
    work = dest/"tex"
    populate(work, parts)
    for n in range(1,4):
        with (dest/f"pass-{n}.txt").open("xb") as out:
            subprocess.run(["xelatex","-no-shell-escape","-halt-on-error",
                            "-interaction=nonstopmode","main.tex"],cwd=work,
                           stdout=out,stderr=subprocess.STDOUT, check=True)
    log = (work/"main.log").read_text("utf8",errors="replace")
    flags = [line for line in log.splitlines() if any(t in line for t in
             ("undefined", "multiply defined", "Missing character", "Overfull", "Rerun to get"))]
    require(not flags,"请复查编译日志 " + str(flags[:5]))
    shutil.copyfile(work/"main.pdf", dest/"thesis.pdf")


def verify(book, dest):
    import pymupdf
    from tools.pdf_audit import audit as layout
    base = ROOT/book/"showcase"
    src, pdf = dest/"latex-source.zip", dest/"thesis.pdf"
    parts = members(book)
    with ZipFile(src) as z:
        require(len(z.namelist())==len(parts) and set(z.namelist())==set(parts) and
                all(z.getinfo(n).file_size==len(v) and z.read(n)==v for n,v in parts.items()),
                "归档和正文来源不符")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        populate(work, parts)
        if book=="study":
            from evaluation import artifacts
            data = [json.loads((base/f).read_text("utf8")) for f in
                    ("scores.json","calibration.json","sensitivity.json")]
            tests = artifacts.summary_checks(base)
            tests.update(artifacts.check_paper(work,*data))
            tests.update(artifacts.check_pdf(pdf,*data,exact=True))
            issues = {key:err for key,err in tests.items() if err}
            require(not issues, str(issues))
            # Check the three scales on the *same* test rows in both abstracts.
            losses = data[2]["datasets"]
            with pymupdf.open(pdf) as reading:
                abstracts = [re.sub(r"\s+", "", page.get_text()) for page in (reading[1],reading[2])]
            for scale in ("unit","fixed_sqrt_d","fitted"):
                pair = [format(losses[k]["p_on_full_test"][scale]["nll"], ".3f")
                        for k in ("CLINC150","BANKING77")]
                require(all(re.search(pair[0].replace(".",r"\.") + r"(?:和|and)" +
                                      pair[1].replace(".",r"\."), a) for a in abstracts),
                        "摘要的两组四例校准损失和公开记录不一致")
        else:
            from vision.audit import audit
            from evaluation.vision.extra import audit as extra
            for file in ("C10.npz","C100.npz","control.npz","metrics.csv","detail.json","extension.json"):
                shutil.copyfile(base/file,work/file)
            shutil.copyfile(pdf,work/"main.pdf")
            shutil.copyfile(src,work/"latex-source.zip")
            audit(work)
            extra(work)
            # Count changed predictions in the full repeated-test array, not
            # distinct images. Both classifiers can be wrong in different ways.
            import numpy as np
            with np.load(base/"C100.npz", allow_pickle=False) as observation:
                raw = observation["pred"][0,2]
                y = observation["truth"]
            w, rs = raw[:,2], raw[:,3]
            changed = w!=rs
            counts = tuple(int(v.sum()) for v in (
                changed, changed & (w==y), changed & (rs==y), changed & (w!=y) & (rs!=y)))
            require(counts==(8814,1953,2041,4820), "百类重采样判决分解不符")
            with pymupdf.open(pdf) as reading:
                body = re.sub(r"[\s,，]", "", "".join(p.get_text() for p in reading))
            section = re.search("将W和RS的预测按轮次与测试行号配对.*?仍有较大差异",body)
            require(section and re.search("仅W正确的有1953对仅RS正确的有2041对另有4820对",section[0])
                    and all(str(v) in section[0] for v in counts), "修订稿分解计数或顺序不符")
    with pymupdf.open(pdf) as doc:
        report = layout(doc,range(1,len(doc)+1),8)
        warnings = [(i+1,v["flags"]) for i,v in enumerate(report["pages"])
                    if set(v["flags"])-{"small_text"}]
        require(not warnings and len(doc)==85 and not report["invalid_internal_bookmarks"],
                f"版面异常 {warnings}")
        return {"pages":len(doc), "bookmarks":len(doc.get_toc()),
                "internal_links":report["internal_links"],
                "small_text_pages":[i+1 for i,v in enumerate(report["pages"]) if "small_text" in v["flags"]],
                "pdf":digest(pdf), "zip":digest(src), "original_source":digest(base/"latex-source.zip"),
                "metrics":digest(base/"metrics.csv")}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    cmd = p.add_subparsers(dest="cmd",required=True)
    b = cmd.add_parser("build", help="仅在新目录排版已核验的本项目源文件")
    b.add_argument("book", choices=BOOKS)
    b.add_argument("output", type=Path)
    cmd.add_parser("check", help="离线复查仓库内两篇修订稿，不需要 TeX")
    a = p.parse_args()
    if a.cmd=="build":
        build(a.book,a.output)
        print(json.dumps(verify(a.book,a.output),indent=2))
    else:
        expected = json.loads((EDITIONS/"manifest.json").read_text("utf8"))
        for book in BOOKS:
            status = verify(book,EDITIONS/book)
            require(status==expected[book], "文件或排印统计发生变化")
            print(book, status["pages"], "页，核对通过")


if __name__=="__main__":
    main()
