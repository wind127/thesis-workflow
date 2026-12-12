"""Exercise user-facing tools in temporary directories with independent examples.

Each case checks its own observable outcome. Process failures, invalid reports and
unexpected exit codes never count as successful detection. Raw output stays local.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile


CANARY = "synthetic-private"


def _read(path):
    return json.loads(path.read_text(encoding="utf8"))


class _Failure(Exception):
    pass


def _run(repo, folder, tool, *args, code=0, message=None, private=False):
    proc = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(repo / "tools" / (tool + ".py")), *args],
        cwd=folder, encoding="utf8", capture_output=True, timeout=45,
    )
    text = proc.stdout + proc.stderr
    if "Traceback (most recent call last)" in text:
        raise _Failure("程序出现未处理异常")
    if private and (CANARY in text or folder.name in text):
        raise _Failure("输出回显了合成文件名、内容或目录标识")
    if proc.returncode != code:
        raise _Failure("退出状态不符合预期")
    if message and (message not in proc.stderr or proc.stdout):
        raise _Failure("未明确拒绝预设错误或仍输出了数据")
    return proc.stdout


def _init(call, folder, repo, conflict):
    output = folder / "课题 A"
    if conflict:
        output.mkdir()
        (output / "plan.md").write_bytes(b"untouched")
        call("workflow", "init", output.name, code=1, message="未完成")
        return (list(output.iterdir()) == [output / "plan.md"]
                and (output / "plan.md").read_bytes() == b"untouched")
    call("workflow", "init", output.name)
    forms = list((repo / "templates").glob("*.md"))
    ignored = (output / ".gitignore").read_text().splitlines()
    return (len(forms) == 11
            and all(p.read_bytes() == (output / p.name).read_bytes() for p in forms)
            and all((output / p).is_dir() for p in ("manuscript", "private", "runs", "build"))
            and {"private/", "runs/", "build/"} <= set(ignored))


def _demo(call, folder, change):
    call("workflow", "demo", "demo")
    output = folder / "demo"
    if change:
        # A plausible reversal in the reported direction must fail verification.
        report = output / "report.md"
        raw = report.read_bytes()
        if raw.count(b"+8.33") != 1:
            raise _Failure("示例报告缺少预期原值")
        report.write_bytes(raw.replace(b"+8.33", b"-8.33"))
        call("workflow", "verify", "demo", code=1, message="report.md")
        return b"-8.33" in report.read_bytes()
    call("workflow", "verify", "demo")
    with (output / "paired.csv").open(encoding="utf8", newline="") as stream:
        groups = {r["id"]: r["group"] for r in csv.DictReader(stream)}
    return (groups == {f"P{i:02}": g for i, g in enumerate("aaccaaababcd", 1)}
            and _read(output / "counts.json") == {
                "correct_A": 8, "correct_B": 9, "groups": {"a": 6, "b": 2, "c": 3, "d": 1}, "n": 12})


def _compare(call, folder, mode):
    # Rows are intentionally reordered. "01" and "1" are distinct identifiers.
    rows = {"y": "id,label\n01,x\n1,y\n2,z\n",
            "a": "id,prediction\n2,z\n1,x\n01,x\n",
            "b": "id,prediction\n1,y\n01,y\n2,x\n"}
    if mode == "duplicate":
        rows["b"] += "1,y\n"
    elif mode == "substitute":
        rows["b"] = rows["b"].replace("2,x", "3,x")
    for name, body in rows.items():
        (folder / name).write_bytes(body.encode("utf-8-sig"))
    if mode:
        call("workflow", "compare", "y", "a", "b", "out", code=1,
             message="ID 重复" if mode == "duplicate" else "缺少 1 条，多出 1 条")
        return not (folder / "out").exists()
    call("workflow", "compare", "y", "a", "b", "out")
    with (folder / "out/paired.csv").open(encoding="utf8", newline="") as stream:
        groups = {r["id"]: r["group"] for r in csv.DictReader(stream)}
    return (groups == {"01": "b", "1": "c", "2": "b"}
            and "-33.33" in (folder / "out/report.md").read_text(encoding="utf8"))


def _version(call, folder, change):
    source = folder / "章节.txt"
    source.write_bytes(b"1.24")
    call("snapshot", "save", "v.json", source.name)
    if change:
        source.write_bytes(b"1.42")
        call("snapshot", "check", "v.json", code=1, message="发生变化")
    else:
        call("snapshot", "check", "v.json")
    return _read(folder / "v.json")["files"] == [
        {"path": source.name, "size": 4, "sha256": hashlib.sha256(b"1.24").hexdigest()}]


def _paragraph(call, folder, mode):
    (folder / "index.csv").write_text(
        "doc,id,section,page,role,text\n"
        f"A,P1,1,1,结果,甲乙12{CANARY}\nA,P2,1,1,结果,两者一致。\n"
        "B,P1,2,3,方法,取样\n", encoding="utf8")
    if mode == "stats":
        out = call("paragraphs", "index.csv", "--role", "结果", "--stats", private=True)
        return out.splitlines()[1:] == ["A\t结果\t2\t6\t2\t3.0\t4\t2,4"]
    if mode == "context":
        out = call("paragraphs", "index.csv", "--doc", "A", "--id", "P2", "--context", "1")
        return "A/P1" in out and "A/P2" in out and "B/P1" not in out
    # A role filter can leave a single row even though its ID occurs in two documents.
    call("paragraphs", "index.csv", "--id", "P1", "--role", "结果",
         code=2, message="--doc", private=True)
    return True


def _slides(call, folder, raster):
    # Minimal XML for the object inventory only. No presentation software required.
    path = folder / (CANARY+".pptx")
    shape = f"<sp><txBody><p><r><t>{CANARY}</t></r></p></txBody></sp><cxnSp/>"
    pic = ('<pic><blipFill><blip r:embed="M"/></blipFill><spPr><xfrm>'
           '<off x="0" y="0"/><ext cx="100" cy="50"/></xfrm></spPr></pic>')
    with ZipFile(path, "w") as z:
        z.writestr("ppt/presentation.xml", '<presentation xmlns:r="urn:r"><sldIdLst>'
                   '<sldId id="256" r:id="S"/></sldIdLst><sldSz cx="100" cy="50"/></presentation>')
        z.writestr("ppt/_rels/presentation.xml.rels", '<Relationships>'
                   '<Relationship Id="S" Type="slide" Target="slides/s.xml"/></Relationships>')
        z.writestr("ppt/slides/s.xml", '<sld xmlns:r="urn:r"><cSld><spTree>'
                   + (pic if raster else shape) + '</spTree></cSld></sld>')
        if raster:
            z.writestr("ppt/slides/_rels/s.xml.rels", '<Relationships>'
                       '<Relationship Id="M" Type="image" Target="../media/m.png"/></Relationships>')
            z.writestr("ppt/media/m.png", b"fixture")
    result = json.loads(call("pptx_audit", path.name, "--json", private=True))["pages"][0]
    if raster:
        return (set(result["flags"]) == {"single_full_picture", "large_bitmap"}
                and result["max_bitmap_pct"] == 100)
    return not result["flags"] and result["text_objects"] == result["connectors"] == 1


def _pdf(call, folder, mode):
    import pymupdf as pdf
    before, after = folder / (CANARY+".pdf"), folder / "marked.pdf"
    with pdf.open() as doc:
        page = doc.new_page()
        page.insert_text((60, 70), CANARY, fontsize=12)
        if mode == "unfinished":
            page.insert_text((60, 96), "TODO", fontsize=6)
        doc.new_page().insert_text((60, 70), "second")
        doc.set_toc([[1, CANARY, 1]])
        doc.save(str(before))
    original = before.read_bytes()
    if mode == "argument":
        call("pdf_audit", before.name, "--min-font", CANARY+"-draft.pdf",
             code=2, private=True, message="pdf_audit.py")
        return True
    if mode in ("page", "unfinished"):
        out = json.loads(call("pdf_audit", before.name, "--json", private=True))
        expected = ["placeholder", "small_text"] if mode == "unfinished" else []
        return (before.read_bytes() == original and out["bookmarks"] == 1
                and [sorted(p["flags"]) for p in out["pages"]] == [expected, []])
    with pdf.open(before) as doc:
        doc[0].add_text_annot((50, 70), CANARY)
        if mode == "edit":
            doc[1].insert_text((60, 110), "changed")
        doc.save(str(after))
    edit = mode == "edit"
    report = json.loads(call("annotation_check", before.name, after.name, "--pages", "1",
                             "--json", code=int(edit), private=True))
    if edit:
        return any(c["page"] == 2 and {"render", "text"} <= set(c["flags"])
                   for c in report["changes"]) and not report["passed"]
    return (report["passed"] and report["added_pages"] == report["visible_pages"] == [1]
            and before.read_bytes() == original)


def evaluate(repo: Path) -> list[dict]:
    """Run independent CLI cases against a given checkout, returning safe summaries."""
    repo = Path(repo).resolve()
    cases = [
        ("workspace_new", "clean", "新建工作区，检查十一张表与私有目录忽略项", _init, repo, False),
        ("workspace_existing", "fault", "已有工作区拒绝覆盖，保留原计划", _init, repo, True),
        ("demo_counts", "clean", "逐项核对十二个零件的四组归属与复算结果", _demo, False),
        ("demo_sign", "fault", "识别报告中准确率净差的符号反转", _demo, True),
        ("compare_rows", "clean", "乱序配对，保留前导零和负差", _compare, ""),
        ("compare_duplicate", "fault", "拒绝重复编号且不创建成品", _compare, "duplicate"),
        ("compare_members", "fault", "总数相同但成员被替换时拒绝配对", _compare, "substitute"),
        ("snapshot_same", "clean", "独立核对中文文件名、字节数与摘要", _version, False),
        ("snapshot_change", "fault", "识别文件长度不变的数值改动", _version, True),
        ("paragraph_stats", "clean", "分组只计汉字，统计输出不含段落", _paragraph, "stats"),
        ("paragraph_context", "clean", "邻段检索不跨文档", _paragraph, "context"),
        ("paragraph_collision", "fault", "跨文档同号即使用途不同也须指定文档", _paragraph, "ambiguous"),
        ("slides_objects", "clean", "识别可编辑文字对象与连接线", _slides, False),
        ("slides_flattened", "fault", "检测整张位图覆盖的幻灯片", _slides, True),
        ("pdf_clean", "clean", "正常两页无误报，书签标题不回显", _pdf, "page"),
        ("pdf_marker", "fault", "准确定位含小字和占位符的页面", _pdf, "unfinished"),
        ("pdf_arguments", "fault", "误将文件名填入字号参数时不得回显", _pdf, "argument"),
        ("annotation_added", "clean", "只新增可见批注且页码符合约定", _pdf, "added"),
        ("annotation_edit", "fault", "仅预期首页批注时仍能识别第二页正文改动", _pdf, "edit"),
    ]
    results = []
    for key, kind, description, fn, *args in cases:
        try:
            with tempfile.TemporaryDirectory() as folder:
                tmp = Path(folder)
                def call(tool, *params, **kwargs):
                    return _run(repo, tmp, tool, *params, **kwargs)
                if not fn(call, tmp, *args):
                    raise _Failure("结果内容不符合独立预期")
        except _Failure as exc:
            problem = str(exc)
        except ImportError:
            problem = "缺少评测依赖，请安装 PyMuPDF"
        except subprocess.TimeoutExpired:
            problem = "命令运行超时"
        except Exception:
            problem = "样例构造、执行或结果解析失败"
        else:
            problem = ""
        results.append(dict(id=key, kind=kind, passed=not problem,
                            detail=description + ("（" + problem + "）" if problem else "")))
    return results
