"""为显式列出的本地文件保存或核对 SHA-256 清单。"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import unicodedata


def relative_name(value: str, *, cli: bool = False) -> str:
    """清单只接受规范的相对路径，命令行还接受本机分隔符和 ./ 前缀。"""
    if not isinstance(value, str):
        raise ValueError("路径必须是字符串")
    if cli:
        value = value.replace(os.sep, "/").removeprefix("./")
    for part in value.split("/"):
        if (
            not part
            or part.endswith((".", " "))
            or re.search(r'[\x00-\x1f\x7f<>:"\\|?*\ud800-\udfff]', part)
            or re.fullmatch(r"CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³]|CONIN\$|CONOUT\$",
                            part.split(".")[0].rstrip(), re.IGNORECASE)
        ):
            raise ValueError(f"不接受此路径 {value!r}")
    return value


def local_file(name: str, *, new: bool = False) -> Path:
    """逐级检查，禁止经符号链接、Windows 联接点等间接访问文件。"""
    path = Path()
    parts = name.split("/")
    for index, part in enumerate(parts):
        path /= part
        final = index == len(parts) - 1
        try:
            info = path.lstat()
        except FileNotFoundError:
            if new and final:
                break
            raise
        attrs = getattr(info, "st_file_attributes", 0)
        if stat.S_ISLNK(info.st_mode) or attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"不接受链接或重解析点 {path}")
        if not final and not stat.S_ISDIR(info.st_mode):
            raise ValueError(f"父路径不是目录 {path}")
        if final:
            if new:
                raise ValueError(f"清单已存在，拒绝覆盖 {path}")
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError(f"只接受没有硬链接的普通文件 {path}")
    if not path.resolve(strict=not new).is_relative_to(Path.cwd().resolve()):
        raise ValueError(f"路径超出当前目录 {path}")
    return path


def inputs(record: str, names: list[str]) -> list[Path]:
    if not names:
        raise ValueError("文件列表为空")
    seen = set()
    for name in [record, *names]:
        key = unicodedata.normalize("NFC", relative_name(name)).casefold()
        if key in seen:
            raise ValueError(f"清单与输入重名或重复指定文件 {name}")
        seen.add(key)
    paths = [local_file(name) for name in names]
    # 同一文件还可能有不同的短文件名。
    identities = set()
    existing = paths + ([Path(record)] if Path(record).exists() else [])
    for path in existing:
        info = path.stat()
        identity = (info.st_dev, info.st_ino)
        if identity in identities:
            raise ValueError(f"文件重复 {path}")
        identities.add(identity)
    return paths


def fingerprint(path: Path) -> dict:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
        after = os.fstat(stream.fileno())
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError(f"读取时文件发生变化 {path}")
    return {"path": path.as_posix(), "size": after.st_size, "sha256": digest.hexdigest()}


def save(record: str, files: list[str]) -> None:
    target = local_file(record, new=True)
    paths = inputs(record, [relative_name(name, cli=True) for name in files])
    data = {"version": 1, "files": [fingerprint(path) for path in paths]}
    content = json.dumps(data, ensure_ascii=False, indent=2)
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(content + "\n")
    print(f"已记录 {len(paths)} 个文件 → {record}")


def unique_keys(pairs: list[tuple]) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("清单中的 JSON 字段重复")
    return obj


def check(record: str) -> None:
    data = json.loads(local_file(record).read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    if (
        not isinstance(data, dict)
        or set(data) != {"version", "files"}
        or type(data["version"]) is not int
        or data["version"] != 1
        or not isinstance(data["files"], list)
    ):
        raise ValueError("清单结构或版本无效")
    rows = data["files"]
    for index, row in enumerate(rows, 1):
        if (
            not isinstance(row, dict)
            or set(row) != {"path", "size", "sha256"}
            or type(row["size"]) is not int
            or row["size"] < 0
            or not isinstance(row["sha256"], str)
            or not re.fullmatch("[a-f0-9]{64}", row["sha256"])
        ):
            raise ValueError(f"清单第 {index} 条无效")
    paths = inputs(record, [row["path"] for row in rows])
    changed = [str(path) for path, row in zip(paths, rows) if fingerprint(path) != row]
    if changed:
        raise ValueError("文件内容或大小发生变化 " + ", ".join(changed))
    print(f"核对通过，{len(paths)} 个文件的大小和 SHA-256 均一致")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("save", help="新建清单")
    create.add_argument("record", metavar="记录.json")
    create.add_argument("files", nargs="+", metavar="文件")
    verify = commands.add_parser("check", help="核对清单")
    verify.add_argument("record", metavar="记录.json")
    args = parser.parse_args()
    try:
        record = relative_name(args.record, cli=True)
        if args.command == "save":
            save(record, args.files)
        else:
            check(record)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"核对工具出错，{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
