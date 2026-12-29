"""生成工作区、复算配对实验或重建 NLP 示范论文。仅 thesis 子命令需要额外依赖。"""

import argparse
import csv
import json
import sys
from pathlib import Path

from paired import build, demo_inputs
import writing

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ("truth.csv", "a.csv", "b.csv")


def save(directory, data):
    directory.mkdir(parents=True, exist_ok=False)
    # 完成标志最后写。运行中断则保留现场，用新目录重试。
    for name, content in data.items():
        target = directory / name
        target.parent.mkdir(exist_ok=True)
        with target.open("xb") as f:
            f.write(content)


def init(directory):
    files = {p.name: p.read_bytes() for p in sorted((ROOT / "templates").glob("*.md"))}
    if not files:
        raise ValueError("找不到 templates 目录下的工作表")
    files.update(writing.workspace_files())
    files[".gitignore"] = b"private/\nruns/\nbuild/\n.env*\n*.key\n*.pem\n"
    files["README.md"] = (
        "# 我的研究记录\n\n从 [plan.md](plan.md) 开始。先写一个问题和一条可能推翻判断的证据。\n"
        "写作先读 [写作约定](AGENTS.md)，按任务选用 [31 项清单](writing-checklist.md)。\n"
        "用 [分节工作表](section.md) 记录原段、保留范围和证据，按 [审核单](review.md) 复核。\n"
        "按实验、图表和章节复制对应的记录表。首次使用前确认本目录和 Git 远端的可见范围。\n"
        "原始资料放在 private/，逐项运行放在 runs/，预览放在 build/。这些目录默认忽略。\n"
        "正式源稿放在 manuscript/，保留唯一入口。大改前后分别登记版本和证据位置。\n"
    ).encode()
    save(directory, files)
    for name in ("private", "runs", "build", "manuscript"):
        (directory / name).mkdir()


def verify(directory):
    def load(name):
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"{name} 缺失或不是普通文件")
        return path.read_bytes()

    try:
        manifest = json.loads(load("manifest.json"))
    except RecursionError as exc:
        raise ValueError("manifest.json 嵌套过深，请检查清单结构") from exc
    if not isinstance(manifest, dict) or type(manifest.get("demo")) is not bool:
        raise ValueError("无法识别清单")
    # 只读固定名称，绝不把清单中的任意字符串当路径。
    parts = load("parts.csv") if manifest["demo"] else None
    expected = build({name: load(name) for name in INPUTS}, parts)
    changed = [name for name, raw in expected.items() if load(name) != raw]
    if changed:
        raise ValueError("复算不一致，检查 " + ", ".join(changed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    task = commands.add_parser("brief", help="列出写作任务或打印对应的起草、改稿与复核指令")
    task.add_argument("role", nargs="?", help="例如 结果分析、本章小结")
    task.add_argument("--mode", metavar="{起草,改稿,复核}", default="起草")
    for name, help_text in [
        ("init", "创建带写作约定、清单和工作表的本地工作区"),
        ("demo", "运行仓库中的合成零件示例"),
        ("compare", "比较两份单标签预测，会在新目录保存三份输入的副本"),
        ("verify", "复算并逐字节核对报告与清单"),
        ("thesis", "在新目录完整复算与编译少样本文本分类示范论文"),
    ]:
        sub = commands.add_parser(name, help=help_text)
        if name == "compare":
            for field in ("truth", "a", "b"):
                sub.add_argument(field, type=Path)
        if name == "thesis":
            sub.add_argument("--cache", type=Path, default=ROOT / "local" / "nlp",
                             help="公开输入和句向量缓存，默认 local/nlp")
        sub.add_argument("directory", type=Path, help="核对目录" if name == "verify" else "新目录")
    args = parser.parse_args()
    try:
        if args.command == "brief":
            print(writing.brief(args.role, args.mode))
            return 0
        directory = args.directory
        if args.command == "init":
            init(directory)
            print(f"写作约定、复核清单与工作表已复制到 {directory}")
        elif args.command == "thesis":
            sys.path.insert(0, str(ROOT))
            sys.path.insert(0, str(ROOT / "study"))
            try:
                from pipeline import run
            except ImportError as exc:
                raise ValueError(f"请在独立环境中安装 study/requirements.txt。{exc}") from exc
            run(args.cache.resolve(), directory.resolve(), init)
        elif args.command == "verify":
            verify(directory)
            print("逐条计数、图表、报告和 SHA-256 清单一致。")
        else:
            if args.command == "demo":
                parts = (ROOT / "examples" / "parts.csv").read_bytes()
                data = build(demo_inputs(parts), parts)
            else:
                paths = (args.truth, args.a, args.b)
                data = build({k: p.read_bytes() for k, p in zip(INPUTS, paths)})
            save(directory, data)
            print(f"请打开 {directory / 'report.md'}，目录内含输入副本，请核对分享范围。")
    except (ValueError, OSError, csv.Error) as exc:
        print(f"未完成。{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
