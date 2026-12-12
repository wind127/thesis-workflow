"""核对章、节、段落与图表的编排记录。只输出编号和计数。"""
import argparse
import json
import re
from pathlib import Path

if __package__:
    from .paragraphs import HAN
else:
    from paragraphs import HAN


def require(ok, message):
    if not ok:
        raise ValueError(message)


def filled(record, names, location):
    for name in names.split():
        value = record.get(name)
        require(isinstance(value, str) and value.strip(), f"{location} 缺少非空文字 {name}")


def audit(data, plan_only=False):
    """Return a row per section. Match actual items by reading order, not float page."""
    require(isinstance(data, dict), "输入应为对象")
    actual = [] if plan_only else data.get("actual")
    require(isinstance(actual, list), "缺少 actual 数组，只查计划可加 --plan")
    seen, rows = set(), []
    cursor = 0

    def visit(node, location):
        nonlocal cursor
        require(isinstance(node, dict), f"{location} 应为对象")
        filled(node, "id type", location)
        key, kind = node["id"], node["type"]
        require(re.fullmatch(r"[a-zA-Z0-9_.:-]{1,64}", key), f"{location} 编号格式错误")
        require(key not in seen, f"{key} 重复编号")
        seen.add(key)
        if kind == "section":
            filled(node, "title question", key)
            bounds, items = node.get("direct"), node.get("items")
            require(isinstance(bounds, list) and len(bounds) == 2 and
                    all(type(x) is int for x in bounds) and 0 <= bounds[0] <= bounds[1],
                    f"{key} direct 应为由小到大的两个非负整数")
            require(isinstance(items, list) and items, f"{key} 需要非空的 items 数组")
            direct = 0
            total = bounds.copy()
            count = 0
            targets = {}
            for i, child in enumerate(items):
                lo, hi, n = visit(child, f"{key} 第 {i+1} 项")
                total[0] += lo
                total[1] += hi
                count += n
                if child["type"] == "paragraph":
                    direct += n
                    targets[child["id"]] = i
            for i, item in enumerate(items):
                if item["type"] in ("figure", "table", "equation"):
                    a, b = item["before"], item["after"]
                    require(a in targets and b in targets and targets[a] < i < targets[b],
                            f"{item['id']} 引入和解释应指向本节前后的段落")
            rows.append(dict(id=key, direct=bounds, total=total,
                             written=None if plan_only else direct,
                             subtotal=None if plan_only else count))
            return total[0], total[1], count

        require(kind in ("paragraph", "figure", "table", "equation"), f"{key} 未知 type")
        filled(node, "given add next" if kind == "paragraph" else "purpose before after", key)
        if plan_only:
            return 0, 0, 0
        require(cursor < len(actual), f"实稿缺少 {key}")
        row = actual[cursor]
        cursor += 1
        require(isinstance(row, dict) and row.get("id") == key,
                f"实稿第 {cursor} 项应为 {key}，请核对遗漏与次序")
        require(type(row.get("page")) is int and row["page"] > 0, f"{key} page 应为正整数")
        filled(row, "evidence", key)
        if kind == "paragraph":
            filled(row, "text", key)
            return 0, 0, len(HAN.findall(row["text"]))
        filled(row, "number", key)
        return 0, 0, 0

    root = data.get("plan")
    require(isinstance(root, dict) and root.get("type") == "section", "plan 须以 section 起始")
    visit(root, "plan")
    require(cursor == len(actual), "实稿末尾存在计划以外的项目")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--plan", action="store_true", help="仅检查计划")
    args = parser.parse_args()
    try:
        data = json.loads(args.path.read_text("utf-8-sig"))
        rows = audit(data, args.plan)
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError):
        parser.exit(2, "无法读取，请检查文件、UTF-8 编码、JSON 格式和嵌套深度。\n")
    except ValueError as exc:
        parser.exit(2, str(exc) + "\n")
    print("编号\t直属参考\t含下级参考\t直属实际\t含下级实际")
    for r in rows:
        a, b = r["direct"]
        c, d = r["total"]
        written = r["written"]
        note = "（复读直属文字）" if not args.plan and not a <= written <= b else ""
        print(r["id"], f"{a}–{b}", f"{c}–{d}", "-" if args.plan else written,
              "-" if args.plan else r["subtotal"], note, sep="\t")
    print("仅核对记录结构和篇幅。语义衔接、证据与排版请另行复核。")


if __name__ == "__main__":
    main()
