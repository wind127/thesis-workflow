"""Exercise a trusted checkout using only its command line and synthetic files."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ROLES = {
    "摘要": "01 02 03 21", "绪论": "04 05 06 07 23", "研究现状": "05 22 23",
    "相关技术": "08 12 23 26", "章首": "06 09 23", "数据与特性": "11 17 24 25",
    "方法设计": "10 11 12 26 27 28", "公式与算例": "12 26 28", "实验设计": "13 14 24 29",
    "参数实验": "13 14 15 29", "结果分析": "13 14 15 23 25", "系统设计": "10 30 31",
    "本章小结": "16 17 18 23", "总结与展望": "03 19 20 21",
}
MODES = {"起草": "候选正文", "改稿": "最小修订", "复核": "只读"}
MARK = "FAKE_PRIVATE_MARKER"
FILES = ("tools/workflow.py", "tools/paired.py", "tools/writing.py",
         "docs/writing-standard.md", "docs/writing-checklist.md")


def digest(text):
    return sha256(text.replace("\r\n", "\n").encode()).hexdigest()


def command(root, cwd, *args):
    return subprocess.run([sys.executable, "-B", "-X", "utf8", root/"tools/workflow.py", *args],
                          cwd=cwd, capture_output=True, encoding="utf8", timeout=45)


def matrix(root, work):
    rows, prompts = [], {}
    for role, expected in ROLES.items():
        for mode, word in MODES.items():
            p = command(root, work, "brief", role, "--mode", mode)
            ids = re.findall(r"^- (\d\d)　", p.stdout, re.M)
            ok = (p.returncode == 0 and id_list(ids) == expected and word in p.stdout
                  and p.stdout.startswith(f"# {mode} · {role}\n") and not list(work.iterdir()))
            rows.append(dict(role=role, mode=mode, ok=ok, sha256=digest(p.stdout)))
            prompts[role, mode] = p.stdout.strip()
    return rows, prompts


def id_list(ids):
    return " ".join(ids)


def trials(standard, checklist):
    good = ["brief", "公式与算例", "--mode", "改稿"]
    init = ["init", "fresh"]
    eq = next(l for l in standard.splitlines(True) if l.startswith("| 公式与算例 |"))
    head = next(l for l in standard.splitlines(True) if l.startswith("| 章首 |"))
    intro = next(l for l in standard.splitlines(True) if l.startswith("| 摘要 |"))
    rule = next(l for l in checklist.splitlines(True) if l.startswith("| 12 |"))
    yield "C01", "默认改稿", standard, checklist, good
    yield "C02", "合法备注", standard+"\n补充说明。\n", checklist, good
    yield "C03", "任务换序", standard.replace(eq,"").replace(head,eq+head), checklist, good
    yield "C04", "创建新目录", standard, checklist, init
    yield "C05", "已存在的工作区应受保护", standard, checklist, ["init", "existing"]
    yield "F01", "重复任务", standard+eq, checklist, good
    yield "F02", "不合法编号", standard.replace("12 26 28 |","12 26 99 |"), checklist, good
    yield "F03", "清单缺项", standard, checklist.replace(rule,""), good
    yield "F04", "重复检查项", standard, checklist+rule, good
    yield "F05", "任务丢失但仍覆盖全部编号", standard.replace(eq,""), checklist, init
    yield "F06", "去掉必需核对项且总覆盖不变", standard.replace("12 26 28 |","26 28 |"), checklist, good
    yield "F07", "两项任务互换编号", standard.replace(intro,intro.replace("01 02 03 21","12 26 28")).replace(eq,eq.replace("12 26 28","01 02 03 21")), checklist, good
    yield "F08", "缺少语体规则标题时初始化", standard.replace("## 正文的语气和句间关系","## 未知标题"), checklist, init
    yield "F09", "只剩空白的检查动作", standard, checklist.replace(rule,"| 12 |    | 手算 |\n"), good
    yield "F10", "只剩空白的任务说明", standard.replace(eq,"| 公式与算例 | 12 26 28 |    |\n"), checklist, good
    yield "F11", "无效模式不应回显误贴的文字", standard, checklist, ["brief", "章首", "--mode", MARK]
    yield "F12", "未知任务", standard, checklist, ["brief", MARK]
    yield "F13", "任务被替换成陌生名称", standard.replace("| 章首 |","| 无名用途 |"), checklist, init
    yield "F14", "重复的行文要求标题", standard+"\n## 正文的语气和句间关系\n", checklist, good


def faults(root, scratch):
    tmp, cwd = scratch/"tool", scratch/"work"
    tmp.mkdir()
    (tmp/"tools").mkdir()
    (tmp/"docs").mkdir()
    for f in FILES[:3]:
        shutil.copyfile(root/f, tmp/f)
    shutil.copytree(root/"templates", tmp/"templates")
    standard, checklist = [(root/f).read_text("utf8") for f in FILES[-2:]]
    rows = []
    for name, purpose, s, c, args in trials(standard, checklist):
        if name.startswith("F") and name not in ("F11","F12") and (s,c)==(standard,checklist):
            raise ValueError("故障没有施加 " + name)
        for target, raw in zip(FILES[-2:], (s,c)):
            (tmp/target).write_text(raw, encoding="utf8")
        work = cwd/name
        old = work/"existing"
        old.mkdir(parents=True)
        (old/"AGENTS.md").write_text("keep", encoding="utf8")
        p = command(tmp, work, *args)
        leak = MARK in p.stderr + p.stdout
        updated = ((old/"AGENTS.md").read_text("utf8") != "keep" or len(list(old.iterdir()))!=1)
        dest = work/"fresh"
        if name=="C04":
            ok = (p.returncode == 0 and all((dest/f).is_file() for f in ("AGENTS.md","writing-checklist.md")))
        elif name in {"C01","C02","C03"}:
            ok = p.returncode==0 and "最小修订" in p.stdout and not dest.exists()
        else:
            ok = p.returncode in (1,2) and bool(p.stderr.strip()) and not p.stdout and not dest.exists()
        crash = "Traceback" in p.stderr or p.returncode not in (0,1,2)
        rows.append(dict(id=name, purpose=purpose, ok=bool(ok and not (crash or leak or updated)),
                         status=p.returncode, echoed=leak, crash=crash, partial=dest.exists() and name!="C04"))
    return rows


def measure(root):
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        checks, prompts = matrix(root, base)
        cases = faults(root, base)
    return dict(sources={f:digest((root/f).read_text("utf8")) for f in FILES},
                matrix=checks, trials=cases), prompts


def dump(path, data):
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
        f.write("\n")


def packet(prompts):
    cases = json.loads((HERE/"cases.json").read_text("utf8"))
    if [row["role"] for row in cases] != list(ROLES):
        raise ValueError("题库与任务不对应")
    return [dict(id=r["id"], instructions=prompts[r["role"],r["mode"]], task=r["input"]) for r in cases]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=REPO, help="仅指定可信项目根目录")
    p.add_argument("--save", type=Path)
    p.add_argument("--packet", type=Path)
    p.add_argument("--expect", type=Path)
    args = p.parse_args()
    checks, prompts = measure(args.root.resolve())
    if args.save:
        dump(args.save, checks)
    if args.packet:
        dump(args.packet, packet(prompts))
    failed = []
    for items in (checks["matrix"], checks["trials"][:5], checks["trials"][5:]):
        print(sum(x["ok"] for x in items), "/", len(items))
        failed.extend(row for row in items if not row["ok"])
    for item in failed:
        print(item.get("id",item.get("role")), item.get("purpose",item.get("mode")))
    if args.expect:
        return int(checks != json.loads(args.expect.read_text("utf8")))
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
