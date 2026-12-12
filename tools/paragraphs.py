"""从已核页的 UTF-8 段落表按用途查段，比对各文档的正文汉字分布。"""
import argparse
import csv
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

FIELDS = ["doc", "id", "section", "page", "role", "text"]
HAN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")


def read_table(path):
    docs = defaultdict(list)
    keys = set()
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f, strict=True)
        if next(rows, None) != FIELDS:
            raise ValueError("首行应为 " + ",".join(FIELDS))
        for row in rows:
            if len(row) != len(FIELDS) or any(not x.strip() for x in row):
                raise ValueError(f"第 {rows.line_num} 行列数或内容不完整")
            if any(not x.isprintable() or x.strip() != x for x in row):
                raise ValueError(f"第 {rows.line_num} 行含控制字符或首尾空格，请先整理为每段一行")
            doc, key, section, page, role, text = row
            if (doc, key) in keys:
                raise ValueError(f"第 {rows.line_num} 行段号在同一文档内重复")
            if not re.fullmatch(r"[1-9][0-9]*", page):
                raise ValueError(f"第 {rows.line_num} 行起始文件页必须为正整数")
            if docs[doc] and int(page) < docs[doc][-1]["page"]:
                raise ValueError(f"第 {rows.line_num} 行页码回退，请按原文阅读顺序排列")
            keys.add((doc, key))
            docs[doc].append(dict(doc=doc, id=key, section=section, page=int(page),
                                  role=role, text=text, count=len(HAN.findall(text))))
    if not keys:
        raise ValueError("没有段落")
    return docs


def select(docs, args):
    for name, paragraphs in docs.items():
        if args.doc and name != args.doc:
            continue
        for pos, p in enumerate(paragraphs):
            if args.section and p["section"] != args.section:
                continue
            if args.role and p["role"] != args.role:
                continue
            if args.key and p["id"] != args.key:
                continue
            yield name, pos, p


def display(docs, args):
    # 先定位文档，再按节或用途筛选。否则这些条件可能让跨文档重号只剩一条。
    if args.key and not args.doc:
        owners = sum(any(p["id"] == args.key for p in items) for items in docs.values())
        if owners > 1:
            raise ValueError("同一段号出现在多篇文档，请用 --doc 指定一篇")
    selected = list(select(docs, args))
    if not selected:
        raise ValueError("无匹配段落。检查文档代号、节号和用途")
    if args.key:
        doc, index, _ = selected[0]
        selected = [(doc, i, docs[doc][i])
                    for i in range(max(0, index - args.context),
                                   min(len(docs[doc]), index + args.context + 1))]
    if args.stats:
        groups = defaultdict(list)
        for name, _, p in selected:
            groups[name, p["role"]].append(p["count"])
        print("文档\t用途\t段数\t总字数\t最短\t中位数\t最长\t逐段字数（阅读顺序）")
        for (doc, role), n in groups.items():
            print(doc, role, len(n), sum(n), min(n), statistics.median(n), max(n),
                  ",".join(map(str, n)), sep="\t")
    else:
        for doc, _, p in selected:
            body = p["text"]
            if not args.key and len(body) > 24:
                body = body[:24] + "…"
            print(f"{doc}/{p['id']}  {p['section']}  P{p['page']}  "
                  f"{p['role']}  {p['count']} 字  {body}")


class PrivateParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(2, "参数无效，请核对路径引号和查询参数。\n")


def main():
    parser = PrivateParser(prog="paragraphs.py", description=__doc__, allow_abbrev=False)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--doc", help="文档代号")
    parser.add_argument("--section", help="精确节号，不自动计入子节")
    parser.add_argument("--role", help="段落用途")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--stats", action="store_true", help="列字数统计，不打印原段")
    modes.add_argument("--id", dest="key", help="显示一段全文")
    parser.add_argument("--context", type=int, default=0, help="全文模式下前后各取多少段")
    args = parser.parse_args()
    if any(x is not None and not x.strip() for x in (args.key, args.doc, args.section, args.role)):
        parser.exit(2, "筛选值不可为空。\n")
    if args.context < 0 or (args.context and not args.key):
        parser.exit(2, "--context 应与 --id 一起使用，值为非负整数。\n")
    try:
        display(read_table(args.csv), args)
    except (OSError, UnicodeError, csv.Error):
        parser.exit(2, "无法读写，请检查文件、UTF-8 编码及 CSV 格式。\n")
    except ValueError as exc:
        parser.exit(2, str(exc) + "\n")


if __name__ == "__main__":
    main()
