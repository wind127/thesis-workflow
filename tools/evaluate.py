"""公开案例的离线交付检查、实跑审计和固定正反例评测。"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import claims

BASE = "9d0c3bfe765f6f34e89de5df9685a8c0f2f1996d"
TARGETS = {
    "split":"membership", "prediction":"predictions", "duplicate":"metrics_csv",
    "macro":"macro_f1", "mass":"bins", "calibration":"calibration", "pair":"pair_counts",
    "budget":"source_zh_budget", "english":"source_en_accuracy", "conclusion":"source_conclusion",
    "signed":"source_paired_CLINC150", "mean":"table_accuracy", "dispersion":"table_accuracy",
    "f1_table":"table_fscore", "count":"table_moves", "nll":"table_cal-main",
    "plot":"vector_source", "swapped":"plot_cal-reliability", "citation":"bibliography",
    "dangling":"crossrefs", "empty":"layout", "omission":"structure", "pdf_value":"pdf_zh_accuracy",
}


def current_cases(source):
    from evaluation import cases, artifacts, legacy
    def inspect(root, group):
        return artifacts.failures(artifacts.evaluate(root, group, exact=(group=="pdf")))
    # One set of inputs for both policies. No manifest or byte check can score a hit here.
    before = {}
    def both(root, group):
        before[len(before)] = legacy.guard(root,group)
        return inspect(root,group)
    study = cases.benchmark(source, both)
    if {row["id"] for row in study if row["kind"]=="fault"} != set(TARGETS):
        raise ValueError("case list changed")
    for i,row in enumerate(study):
        key = row["id"]
        row["replay_signals"] = sorted(before[i])
        if row["kind"]=="fault":
            row["expected"] = TARGETS[key]
            row["passed"] = TARGETS[key] in row["signals"]
    return study


def counts(cases):
    result = {}
    for kind in ("clean", "fault"):
        rows = [r for r in cases if r["kind"]==kind]
        if not rows:
            raise ValueError("empty stratum")
        result[kind] = {"passed":sum(r["passed"] for r in rows),"total":len(rows)}
    return result


def assessment(before, after):
    def identities(rows):
        return [(r["id"],r["kind"]) for r in rows]
    if (not before or identities(before)!=identities(after)
            or len({r["id"] for r in before})!=len(before)):
        raise ValueError("unaligned baseline")
    return {"baseline": counts(before), "current": counts(after),
            "changed":[new["id"] for old,new in zip(before,after) if old["passed"]!=new["passed"]],
            "failed":[r["id"] for r in after if not r["passed"]], "cases":after}


def release():
    from evaluation import artifacts
    out = artifacts.release(ROOT/"study/showcase")
    n = claims.check("evaluation/claims.json", ROOT)
    out["homepage"] = "" if n==(400,4,2,8) else "首页和总结量化上下文覆盖变化"
    return out


def validate(folder):
    from evaluation import artifacts
    checks = {}
    for component in ("numbers", "paper", "pdf"):
        checks.update(artifacts.evaluate(folder,component))
    record = artifacts.load(folder/"run.json")
    checks["pdf_hash"] = "" if sha256((folder/"main.pdf").read_bytes()).hexdigest()==record["sha256"] else "成稿与运行记录不符"
    cmd = [sys.executable,"-X","utf8",str(ROOT/"tools/snapshot.py"),"check","manifest.json"]
    ok = subprocess.run(cmd,cwd=folder,capture_output=True,timeout=90).returncode==0
    files = {p["path"] for p in artifacts.load(folder/"manifest.json")["files"]}
    required = {p.relative_to(folder).as_posix() for d in (folder,folder/"gen") for p in d.iterdir()
                if p.is_file() and p.suffix in {".json",".csv",".pdf",".tex",".npz",".txt",".md"}}
    if not ok or required-{"manifest.json"}!=files:
        checks["manifest"] = "文件已变化或清单覆盖不完整"
    else:
        checks["manifest"] = ""
    return checks


def run(args):
    from evaluation import artifacts
    start = time.perf_counter()
    record = {"schema":1,"mode":args.command,"python":platform.python_version(),
              "utc":datetime.now(timezone.utc).isoformat(),"baseline_commit":BASE}
    checks = {}
    if args.command in {"benchmark","release"}:
        checks["release"] = release()
    if args.command in {"benchmark","run"}:
        checks["run"] = validate(args.directory.resolve())
    record["checks"] = checks
    ok = True
    for name,group in checks.items():
        failed = artifacts.failures(group)
        print(f"{name} 通过 {len(group)-len(failed)}/{len(group)}")
        for k,v in failed.items():
            print(k, v)
        ok = ok and not failed
    if args.command=="benchmark":
        from evaluation import workflows
        base = ROOT/"evaluation/baseline"
        for name in ("workflows","study"):
            print("评测",name,flush=True)
            old = artifacts.load(base/(name+".json"))
            new = workflows.evaluate(ROOT) if name=="workflows" else current_cases(args.directory.resolve())
            result = assessment(old,new)
            if name=="study":
                result["replay_disagreements"] = [r["id"] for r,s in zip(new,old)
                                                   if r["replay_signals"]!=s["signals"]]
                ok = ok and not result["replay_disagreements"]
            record[name] = result
            ok = ok and not result["failed"]
            for key in ("clean","fault"):
                old_n, new_n = result["baseline"][key],result["current"][key]
                print(f"{key} 原版 {old_n['passed']}/{old_n['total']}  本版 {new_n['passed']}/{new_n['total']}")
            if result["failed"]:
                print("未通过", *result["failed"])
            if result.get("replay_disagreements"):
                print("基线回放差异", *result["replay_disagreements"])
    record["passed"] = ok
    record["seconds"] = round(time.perf_counter()-start,3)
    if args.json:
        with args.json.open("x",encoding="utf8",newline="\n") as file:
            json.dump(record,file,indent=2,ensure_ascii=False,allow_nan=False)
            file.write("\n")
    print("评测通过" if ok else "存在未通过的评测项")
    return 0 if ok else 1


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2,"参数错误，请查阅 --help。\n")


def main():
    cli = Parser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    for c,h in (("release","仅查发布的 PDF、源码包、关键表图和首页数字"),
                ("run","复核一份完整运行的预测、图表、论文和版本清单"),
                ("benchmark","运行以上两组及全部正反例，对照原版记录")):
        sub = commands.add_parser(c,help=h)
        if c!="release":
            sub.add_argument("directory",type=Path,help="由 thesis 子命令生成的完成目录")
        sub.add_argument("--json",type=Path,help="保存到一个新 JSON 文件")
    args=cli.parse_args()
    try:
        if args.json and (args.json.exists() or not args.json.parent.is_dir()):
            raise FileExistsError()
        return run(args)
    except ImportError:
        print("未完成，请安装 study/requirements.txt 中的依赖。",file=sys.stderr)
        return 2
    except FileExistsError:
        print("请为 JSON 选择已有目录下未使用的文件名。",file=sys.stderr)
        return 2
    except Exception as exc:
        # An audit crash is not a valid detection. Do not echo paths or user data.
        print("评测未完成，请核对版本、输入和环境。异常类型",type(exc).__name__,file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
