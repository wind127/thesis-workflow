"""按显式指定的可信项目配置运行仓库内 Python 脚本，保留可核验的阶段记录。"""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time

from snapshot import fingerprint, relative_name, unique_keys

ROOT = Path(__file__).resolve().parents[1]
RECORD = ".project.json"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def checked(path, *, directory=False, missing=False):
    # lstat 逐层拒绝链接，包括 Windows 目录联接。允许尚未填充的缓存。
    for item in [*reversed(path.parents), path]:
        try:
            info = item.lstat()
        except FileNotFoundError:
            if missing:
                return False
            raise
        require(not stat.S_ISLNK(info.st_mode) and
                not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                "路径包含链接或重解析点")
        if directory or item != path:
            require(stat.S_ISDIR(info.st_mode), "需要普通目录")
        else:
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "需要独立的普通文件")
    return True


def read(path):
    checked(path)
    return json.loads(path.read_text("utf-8"), object_pairs_hook=unique_keys)


def digest(path):
    checked(path)
    return fingerprint(path)["sha256"]


def save(path, state):
    data = json.dumps(state, ensure_ascii=False, indent=2) + "\n"
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="wb") as tmp:
        tmp.write(data.encode())
    os.replace(tmp.name, path)


def config(path):
    require(path.is_relative_to(ROOT) and path.suffix == ".json", "请指定仓库内可信的 JSON 配置")
    obj = read(path)
    require(isinstance(obj, dict) and set(obj) == {"version", "stages"}
            and type(obj["version"]) is int and obj["version"] == 1
            and isinstance(obj["stages"], list) and obj["stages"], "项目格式错误")
    names, owned = set(), {RECORD}
    for i, stage in enumerate(obj["stages"]):
        require(isinstance(stage, dict) and {"name", "script", "outputs"} <= set(stage)
                <= {"name", "script", "inputs", "outputs", "cache"}, "阶段字段错误")
        name = stage["name"]
        require(isinstance(name, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", name)
                and name not in names, "阶段名无效或重复")
        names.add(name)
        require(relative_name(stage["script"]).endswith(".py"), "阶段必须是 Python 脚本")
        require(isinstance(stage.get("inputs", []), list) and isinstance(stage["outputs"], list),
                "输入和输出必须是列表")
        require(stage["outputs"] or i == len(obj["stages"]) - 1, "只有末尾核验阶段可不声明产物")
        for out in stage["outputs"]:
            key = relative_name(out).casefold()
            require(key not in owned, "多个阶段不能写同名产物")
            owned.add(key)
        if "cache" in stage:
            cache = stage["cache"]
            require(isinstance(cache, dict) and set(cache) == {"dir", "manifest"}, "缓存格式错误")
            relative_name(cache["dir"])
            relative_name(cache["manifest"])
    return obj["stages"]


def dependencies(stage):
    paths = [stage["script"]]
    if "cache" in stage:
        paths.append(stage["cache"]["manifest"])
    for item in stage.get("inputs", []):
        require(isinstance(item, str), "输入名必须为字符串")
        folder, sep, pattern = item.rpartition("/")
        if sep and re.fullmatch(r"\*\.[a-zA-Z0-9]+", pattern):
            base = ROOT / relative_name(folder)
            checked(base, directory=True)
            matches = sorted(p.relative_to(ROOT).as_posix() for p in base.glob(pattern))
            require(matches, "未找到匹配的输入文件")
            paths.extend(matches)
        else:
            paths.append(relative_name(item))
    return {name: digest(ROOT / name) for name in paths}


def assets(stage, *, allow_missing=False):
    if "cache" not in stage:
        return {}
    cache = stage["cache"]
    manifest = read(ROOT / cache["manifest"])
    require(isinstance(manifest, dict) and manifest, "缓存清单为空")
    for key, pair in manifest.items():
        path = ROOT / cache["dir"] / relative_name(key)
        require(isinstance(pair, list) and len(pair) == 2 and isinstance(pair[1], str)
                and re.fullmatch("[0-9a-fA-F]{64}", pair[1]), "缓存清单需要 SHA-256")
        if checked(path, missing=allow_missing):
            require(digest(path) == pair[1].lower(), "缓存文件与声明的 SHA-256 不符")
    return {key: pair[1].lower() for key, pair in manifest.items()}


def outputs(stage, out):
    return {name: digest(out / name) for name in stage["outputs"]}


def launch(path, out, resume):
    stages = config(path)
    stamp = {"python": sys.version, "config": digest(path),
             "runner": digest(Path(__file__).resolve()),
             "snapshot": digest(ROOT / "tools/snapshot.py")}
    record = out / RECORD
    if resume:
        state = read(record)
        require(isinstance(state, dict) and state.get("stamp") == stamp and
                isinstance(state.get("done"), list) and len(state["done"]) <= len(stages),
                "运行记录、解释器、配置或入口有变化，请新建目录")
    else:
        checked(out, directory=True, missing=True)
        out.mkdir(parents=True, exist_ok=False)
        state = {"stamp": stamp, "done": []}
        save(record, state)

    for i, stage in enumerate(stages):
        name = stage["name"]
        before = dependencies(stage)
        if i < len(state["done"]):
            prev = state["done"][i]
            require(isinstance(prev, dict) and prev.get("name") == name
                    and prev.get("inputs") == before and prev.get("cache") == assets(stage)
                    and prev.get("outputs") == outputs(stage, out),
                    f"{name} 的依赖或结果已变化，请新建目录")
            if stage["outputs"]:
                print(f"已核验，跳过 {name}", flush=True)
                continue
            state["done"].pop()
            save(record, state)
        else:
            assets(stage, allow_missing=True)
        for item in stage["outputs"]:
            checked(out / item, missing=True)
        print(f"运行 {name}", flush=True)
        start = time.monotonic()
        result = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / stage["script"]), str(out)],
                                cwd=ROOT, shell=False)
        require(result.returncode == 0, f"{name} 退出码 {result.returncode}，保留运行现场")
        require(before == dependencies(stage) and stamp["config"] == digest(path),
                f"{name} 运行时输入或配置发生变化")
        for earlier, saved in zip(stages[:i], state["done"]):
            require(outputs(earlier, out) == saved["outputs"], f"{name} 改动了已完成的产物")
        state["done"][i:] = [{"name": name, "inputs": before, "cache": assets(stage),
                              "outputs": outputs(stage, out),
                              "seconds": round(time.monotonic() - start, 3)}]
        save(record, state)
    print("所有阶段通过")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("config", type=Path, help="仓库内可信的项目 JSON，执行前请审阅全部脚本")
    p.add_argument("directory", type=Path, help="新输出目录，或配合 --resume 指定原运行目录")
    p.add_argument("--resume", action="store_true", help="核对已有阶段，再接续运行")
    args = p.parse_args()
    try:
        launch(Path(os.path.abspath(args.config)), Path(os.path.abspath(args.directory)), args.resume)
    except (ValueError, OSError, RecursionError) as exc:
        print(f"项目未完成，{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
