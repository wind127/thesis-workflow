"""按显式指定的可信项目配置运行仓库内 Python 脚本，保留可核验的阶段记录。"""
import argparse
from contextlib import contextmanager
from functools import cache
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time
import unicodedata

from snapshot import fingerprint, relative_name, unique_keys

ROOT = Path(__file__).resolve().parents[1]
RECORD = ".project.json"
LOCK = ".project.lock"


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
    return json.loads(path.read_text("utf-8-sig"), object_pairs_hook=unique_keys)


def digest(path):
    checked(path)
    return fingerprint(path)["sha256"]


def save(path, state):
    data = json.dumps(state, ensure_ascii=False, indent=2) + "\n"
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="wb") as tmp:
        tmp.write(data.encode())
    os.replace(tmp.name, path)


@contextmanager
def exclusive_run(out):
    # The record is atomically replaced, so its file handle cannot be the lock.
    path = out / LOCK
    checked(path, missing=True)
    with path.open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("无法独占输出目录，请检查其他运行进程或文件系统锁支持") from exc
        # Closing the handle also releases the lock after failure or interruption.
        yield


def config(path):
    require(path.is_relative_to(ROOT) and path.suffix == ".json", "请指定仓库内可信的 JSON 配置")
    checked(path)
    raw = path.read_bytes()
    obj = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)
    require(isinstance(obj, dict) and set(obj) == {"version", "stages"}
            and type(obj["version"]) is int and obj["version"] == 1
            and isinstance(obj["stages"], list) and obj["stages"], "项目格式错误")
    names, owned, folders = set(), {RECORD, LOCK}, set()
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
            key = unicodedata.normalize("NFC", relative_name(out)).casefold()
            parents = {p.as_posix() for p in Path(key).parents}
            require(key not in owned and key not in folders and owned.isdisjoint(parents),
                    "产物重名或与目录、运行记录冲突")
            folders.update(parents)
            owned.add(key)
        if "cache" in stage:
            cache = stage["cache"]
            require(isinstance(cache, dict) and set(cache) == {"dir", "manifest"}, "缓存格式错误")
            relative_name(cache["dir"])
            relative_name(cache["manifest"])
    return obj["stages"], hashlib.sha256(raw).hexdigest()


def dependencies(stage, file_hash):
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
    return {name: file_hash(ROOT / name) for name in paths}


def assets(stage, file_hash, *, allow_missing=False):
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
            require(file_hash(path) == pair[1].lower(), "缓存文件与声明的 SHA-256 不符")
    return {key: pair[1].lower() for key, pair in manifest.items()}


def outputs(stage, out, file_hash):
    return {name: file_hash(out / name) for name in stage["outputs"]}


def verify_saved(stage, saved, out, file_hash):
    require(isinstance(saved, dict) and saved.get("name") == stage["name"]
            and saved.get("inputs") == dependencies(stage, file_hash)
            and saved.get("cache") == assets(stage, file_hash)
            and saved.get("outputs") == outputs(stage, out, file_hash),
            f"{stage['name']} 的依赖或结果已变化，请新建目录")


def runtime_stamp(path):
    return {"python": sys.version, "config": digest(path),
            "runner": digest(Path(__file__).resolve()),
            "snapshot": digest(ROOT / "tools/snapshot.py")}


def checkpoint(record, stamp, stages):
    state = read(record)
    require(isinstance(state, dict) and state.get("stamp") == stamp and
            isinstance(state.get("done"), list) and len(state["done"]) <= len(stages),
            "运行记录、解释器、配置或入口有变化，请新建目录")
    return state


def launch(path, out, resume):
    stages, config_hash = config(path)
    if resume:
        if not checked(out / LOCK, missing=True):
            # Do not create a lock file in an unrelated or older run.
            checkpoint(out / RECORD, runtime_stamp(path), stages)
    else:
        checked(out, directory=True, missing=True)
        out.mkdir(parents=True, exist_ok=False)
    with exclusive_run(out):
        stamp = runtime_stamp(path)
        require(stamp["config"] == config_hash, "读取时配置发生变化")
        run_stages(stages, path, out, resume, stamp)


def run_stages(stages, path, out, resume, stamp):
    record = out / RECORD
    if resume:
        # Always read the current checkpoint while holding the lock.
        state = checkpoint(record, stamp, stages)
    else:
        state = {"stamp": stamp, "done": []}
        save(record, state)

    # Share reads of common inputs only within one verification pass.
    file_hash = cache(digest)
    for i, stage in enumerate(stages):
        name = stage["name"]
        if i < len(state["done"]):
            verify_saved(stage, state["done"][i], out, file_hash)
            if stage["outputs"]:
                print(f"已核验，跳过 {name}", flush=True)
                continue
            state["done"].pop()
            save(record, state)
        else:
            assets(stage, file_hash, allow_missing=True)
        before = dependencies(stage, file_hash)
        for item in stage["outputs"]:
            checked(out / item, missing=True)
        print(f"运行 {name}", flush=True)
        start = time.monotonic()
        result = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / stage["script"]), str(out)],
                                cwd=ROOT, shell=False)
        require(result.returncode == 0, f"{name} 退出码 {result.returncode}，保留运行现场")
        file_hash = cache(digest)
        require(before == dependencies(stage, file_hash) and stamp == runtime_stamp(path),
                f"{name} 运行时输入、入口或配置发生变化")
        for earlier, saved in zip(stages[:i], state["done"]):
            verify_saved(earlier, saved, out, file_hash)
        state["done"][i:] = [{"name": name, "inputs": before, "cache": assets(stage, file_hash),
                              "outputs": outputs(stage, out, file_hash),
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
