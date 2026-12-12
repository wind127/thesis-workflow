"""按 JSON 约定核对 CSV 汇总值和 Markdown 或 TeX 中带上下文的数字。"""
from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path
import re
import stat
import sys

if __package__:
    from .snapshot import relative_name
else:
    from snapshot import relative_name


NAME = r"[A-Za-z][A-Za-z0-9_]{0,47}"
SLOT = re.compile(r"\[\[(" + NAME + r")\]\]")
NUMBER = re.compile(r"[+-]?(?:[0-9]{1,60}(?:\.[0-9]{1,60})?|\.[0-9]{1,60})(?:[eE][+-]?[0-9]{1,3})?")


class Invalid(ValueError):
    """Only fixed diagnostics and assertion numbers are safe to print."""


def require(ok, message="约定结构无效"):
    if not ok:
        raise Invalid(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "JSON 字段重复")
    return obj


def file_in(root, name, extensions, *, cli=False):
    # The only trusted directory is the one selected on the command line.
    path = root
    parts = relative_name(name, cli=cli).split("/")
    for part in parts:
        path /= part
        info = path.lstat()
        attrs = getattr(info, "st_file_attributes", 0)
        require(not stat.S_ISLNK(info.st_mode) and not attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                "路径不能经过链接或重解析点")
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and path.resolve(strict=True).is_relative_to(root)
            and path.suffix.lower() in extensions, "文件类型或路径不符合约定")
    return path


def load_rows(path, keys):
    require(isinstance(keys, list) and keys and all(isinstance(k, str) for k in keys)
            and len(set(keys)) == len(keys), "须声明唯一的记录键列")
    seen = set()
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        fields = next(reader, [])
        require(all(v.strip() == v and v for v in fields) and len(set(fields)) == len(fields)
                and set(keys) <= set(fields), "CSV 列名为空、重复或缺失")
        for values in reader:
            require(len(values) == len(fields), "CSV 行列数不符")
            row = dict(zip(fields, values))
            key = tuple(row[k] for k in keys)
            require(all(v.strip() == v and v for v in key) and key not in seen,
                    "CSV 记录键为空、含首尾空白或重复")
            seen.add(key)
            rows.append(row)
    require(rows, "CSV 为空")
    return rows


def render(value, digits):
    # Exact decimal half-up rounding, even at a negative tie or for a repeating mean.
    numerator = abs(value.numerator) * 10**digits
    rounded = (2*numerator + value.denominator) // (2*value.denominator)
    s = str(rounded).zfill(digits+1)
    if digits:
        s = s[:-digits] + "." + s[-digits:]
    return ("-" if value < 0 and rounded else "") + s


def measure(rows, rule):
    require(isinstance(rule, dict))
    op = rule.get("op")
    require(op in ("mean", "sum", "count"))
    required = {"op", "where", "n", "digits", "scale"}
    if op != "count":
        required.add("field")
    require(set(rule) == required)
    where, n = rule["where"], rule["n"]
    scale, digits = rule["scale"], rule["digits"]
    require(isinstance(where, dict) and all(
        k in rows[0] and isinstance(v, str) and v.strip() for k, v in where.items()),
        "筛选列或条件无效")
    require(type(n) is int and n > 0 and type(digits) is int and 0 <= digits <= 12
            and type(scale) is int and scale in (1, 100))
    selected = [r for r in rows if all(r[k] == v for k, v in where.items())]
    require(selected, "没有匹配记录")
    require(len(selected) == n, "记录数与约定分母不一致")
    if op == "count":
        result = Fraction(n)
    else:
        field = rule["field"]
        require(isinstance(field, str) and field in rows[0], "找不到指标列")
        require(all(NUMBER.fullmatch(r[field]) for r in selected), "数值缺失、非有限或格式无效")
        result = sum(Fraction(r[field]) for r in selected)
        if op == "mean":
            result /= n
    return render(result * scale, digits)


def inspect_text(text, template, values, index):
    require(isinstance(template, str) and len(template) <= 8192)
    parts = SLOT.split(template)
    keys = parts[1::2]
    literals = parts[::2]
    require(1 <= len(keys) <= 32 and all(k in values for k in keys), "数字标记缺失或未知")
    require(all("[[" not in s and "]]" not in s for s in literals), "数字标记不规范")
    # No regexes from the contract. Literal text separates every numeric capture.
    require(any(s.strip() for s in literals)
            and all(s and re.search(r"[^0-9.+-]", s) for s in literals)
            and all(s[-1] not in "0123456789.+-" for s in literals[:-1])
            and all(s[0] not in "0123456789." for s in literals[1:]), "数字两侧须有明确上下文")
    pattern = re.compile(r"([+-]?[0-9]+(?:\.[0-9]+)?)".join(re.escape(s) for s in literals))
    hit = pattern.search(text)
    require(hit is not None and not pattern.search(text, hit.start() + 1),
            f"第 {index} 处上下文未找到或不唯一")
    for position, (key, observed) in enumerate(zip(keys, hit.groups()), 1):
        require(observed == values[key], f"第 {index} 处第 {position} 项数值或精度不符")
    return keys


def check(contract, root):
    root = Path(root).resolve(strict=True)
    path = file_in(root, contract, {".json"}, cli=True)
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    require(isinstance(data, dict) and set(data) == {"version", "csv", "key", "metrics", "contexts"}
            and type(data["version"]) is int and data["version"] == 1)
    rows = load_rows(file_in(root, data["csv"], {".csv"}), data["key"])
    metrics, contexts = data["metrics"], data["contexts"]
    require(isinstance(metrics, dict) and metrics and isinstance(contexts, list) and contexts)
    values = {}
    for i, (name, rule) in enumerate(metrics.items(), 1):
        require(re.fullmatch(NAME, name), "指标名称格式无效")
        try:
            values[name] = measure(rows, rule)
        except Invalid as exc:
            raise Invalid(f"第 {i} 个指标检查失败，{exc}") from None
    uses, seen = [], set()
    for i, entry in enumerate(contexts, 1):
        require(isinstance(entry, dict) and set(entry) == {"file", "template"})
        source = file_in(root, entry["file"], {".md", ".tex"})
        text = source.read_text(encoding="utf-8-sig")
        keys = inspect_text(text, entry["template"], values, i)
        identity = (source, SLOT.sub("[[]]", entry["template"]))
        require(identity not in seen, "同一上下文重复声明")
        seen.add(identity)
        uses.extend(keys)
    require(set(uses) == set(values), "存在未在正文核验的指标")
    return len(rows), len(values), len(contexts), len(uses)


class PrivateParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "请核对约定文件及根目录参数。\n")


def main(argv=None):
    parser = PrivateParser(description=__doc__, prog="claims.py", allow_abbrev=False)
    parser.add_argument("contract", help="相对于根目录的 JSON 文件")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="可信目录，默认当前工作目录")
    args = parser.parse_args(argv)
    try:
        rows, metrics, contexts, numbers = check(args.contract, args.root)
    except Invalid as exc:
        print(f"核对未通过，{exc}。", file=sys.stderr)
        return 1
    except (OSError, ValueError, RecursionError, RuntimeError, csv.Error):
        print("未能读取约定或材料，请检查相对路径、编码和格式。", file=sys.stderr)
        return 2
    print(f"核对通过，{rows} 行数据，{metrics} 个指标，{contexts} 处上下文，{numbers} 个数字。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
