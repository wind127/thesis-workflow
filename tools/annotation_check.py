"""检查原稿与批注副本。只读全文，报告仅含数量、页码与固定检查项。"""

import argparse
from collections import Counter
from io import StringIO
import json
from pathlib import Path
import sys

if __package__:
    from .pdf_audit import bad_target, internal, page_numbers, pdf
else:
    from pdf_audit import bad_target, internal, page_numbers, pdf


LABELS = {
    "page_count": "两份文件页数不同",
    "geometry": "页面尺寸、裁切或旋转变化",
    "text": "提取文字变化",
    "render": "隐藏批注后画面变化",
    "bookmarks": "原书签丢失、顺序或目标变化",
    "invalid_bookmarks": "批注版存在内部书签目标异常",
    "links": "链接目标或热区变化",
    "invalid_links": "批注版存在内部链接目标异常",
    "removed": "原批注缺失或被修改",
    "no_additions": "未发现新增批注",
    "visibility": "新增批注页与可见变化页不符",
    "expected": "新增批注页或可见变化页不符合预期",
}


def identical(a, b):
    if a.samefile(b):
        return True
    if a.stat().st_size != b.stat().st_size:
        return False
    with a.open("rb") as x, b.open("rb") as y:
        while chunk := x.read(1024 * 1024):
            if chunk != y.read(len(chunk)):
                return False
    return True


def destination(d):
    # 不用保存时可能重排的 PDF 内部对象号来匹配目标。
    return (d.get("kind"), d.get("page"), repr(d.get("to")), d.get("zoom"),
            d.get("nameddest"), d.get("uri"), d.get("file"))


def bookmark_keys(toc):
    ancestors = []
    for level, title, page, dest in toc:
        ancestors[level - 1:] = [title]
        yield level, tuple(ancestors), page, destination(dest)


def preserves_bookmarks(old, new):
    # 新增导航项可以插入，但旧书签必须保留层级、名称、落点与相对顺序。
    remaining = bookmark_keys(new)
    return all(item in remaining for item in bookmark_keys(old))


def link_keys(items):
    return Counter((tuple(d["from"]), destination(d)) for d in items)


def annotations(page):
    # 仅在内存中配对。相同位置的两条同文批注仍计两次。
    return Counter((a.type[0], tuple(a.rect), repr(a.vertices), a.flags,
                    repr(a.colors), repr(a.border), a.opacity, a.info.get("name"),
                    a.info.get("content"), a.info.get("title"), a.info.get("subject"))
                   for a in page.annots())


def render(page, show):
    if page.rect.get_area() > 20_000_000:
        raise ValueError("oversized")
    return page.get_pixmap(dpi=72, alpha=True, annots=show).digest


def compare(old, new, expected=None):
    a, b = old.get_toc(simple=False), new.get_toc(simple=False)
    report = {
        "pages_before": len(old), "pages_after": len(new),
        "bookmarks_before": len(a), "bookmarks_after": len(b),
        "bookmarks_preserved": preserves_bookmarks(a, b),
        "invalid_bookmarks_after": sum(internal(d) and bad_target(d, len(new))
                                       for _, _, _, d in b),
        "links_before": 0, "links_after": 0,
        "internal_before": 0, "internal_after": 0,
        "uri_before": 0, "uri_after": 0,
        "annotations_before": 0, "annotations_after": 0,
        "added": 0, "removed": 0, "added_pages": [], "visible_pages": [],
        "expected_pages": expected, "changes": [],
    }
    issues = []
    if len(old) != len(new):
        issues.append("page_count")
    if not report["bookmarks_preserved"]:
        issues.append("bookmarks")
    if report["invalid_bookmarks_after"]:
        issues.append("invalid_bookmarks")

    for i in range(max(len(old), len(new))):
        p, q = old[i] if i < len(old) else None, new[i] if i < len(new) else None
        l1 = p.get_links() if p is not None else []
        l2 = q.get_links() if q is not None else []
        c1 = annotations(p) if p is not None else Counter()
        c2 = annotations(q) if q is not None else Counter()
        for side, entries in (("before", l1), ("after", l2)):
            report["links_" + side] += len(entries)
            report["internal_" + side] += sum(internal(d) for d in entries)
            report["uri_" + side] += sum(d["kind"] == pdf.LINK_URI for d in entries)
        report["annotations_before"] += c1.total()
        report["annotations_after"] += c2.total()
        added, removed = (c2 - c1).total(), (c1 - c2).total()
        report["added"] += added
        report["removed"] += removed
        if added:
            report["added_pages"].append(i + 1)
        flags = []
        if removed:
            flags.append("removed")
        if link_keys(l1) != link_keys(l2):
            flags.append("links")
        if any(internal(d) and bad_target(d, len(new)) for d in l2):
            flags.append("invalid_links")
        visible = False
        if p is None or q is None:
            flags.append("page_count")
        else:
            if any(getattr(p, k) != getattr(q, k) for k in ("rect", "cropbox", "mediabox", "rotation")):
                flags.append("geometry")
            if p.get_text() != q.get_text():
                flags.append("text")
            if render(p, False) != render(q, False):
                flags.append("render")
            visible = render(p, True) != render(q, True)
            if visible:
                report["visible_pages"].append(i + 1)
            if visible != bool(added):
                flags.append("visibility")
        if expected is not None:
            required = i + 1 in expected
            if required != bool(added) or required != visible:
                flags.append("expected")
        if flags or added or visible:
            report["changes"].append(dict(page=i + 1, added=added, removed=removed, flags=flags))
        issues.extend(flags)

    if not report["added"]:
        issues.append("no_additions")
    report["issues"] = sorted(set(issues))
    report["passed"] = not issues
    return report


def summary(r):
    print("通过" if r["passed"] else "需复核")
    for name, field in (("页数", "pages"), ("书签", "bookmarks"),
                        ("全部链接", "links"), ("内部链接", "internal"),
                        ("URI 链接", "uri"), ("批注", "annotations")):
        print(name, r[field + "_before"], "→", r[field + "_after"])
    print("新增", r["added"], "条，移除", r["removed"], "条")
    print("新增批注页", r["added_pages"], "可见变化页", r["visible_pages"])
    for issue in r["issues"]:
        pages = [c["page"] for c in r["changes"] if issue in c["flags"]]
        print(LABELS[issue], pages or "")


class PrivateParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(2, "请给出两份 PDF 和有效选项，详见 --help。\n")


def main(argv=None):
    parser = PrivateParser(description=__doc__, prog="annotation_check.py")
    parser.add_argument("before", type=Path, help="受审原稿")
    parser.add_argument("after", type=Path, help="另存的批注副本")
    parser.add_argument("--pages", help="预期新增批注的全部页码，例如 1,3-5。始终对比全文。")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    args = parser.parse_args(argv)
    if pdf is None:
        parser.exit(2, "缺少 PyMuPDF，参见 docs/annotation-check.md。\n")
    if hasattr(pdf, "set_messages"):
        pdf.set_messages(stream=StringIO())
    pdf.TOOLS.mupdf_display_errors(False)
    pdf.TOOLS.mupdf_display_warnings(False)
    try:
        if not args.before.is_file() or not args.after.is_file():
            parser.exit(2, "请输入两份可读取的本地文件。\n")
        if identical(args.before, args.after):
            parser.exit(2, "两份输入为同一文件或内容完全相同。\n")
        with pdf.open(args.before) as old, pdf.open(args.after) as new:
            if any(not d.is_pdf or d.needs_pass for d in (old, new)):
                parser.exit(2, "需要两份可直接读取的 PDF 文件。\n")
            try:
                expected = page_numbers(args.pages, len(old)) if args.pages is not None else None
            except ValueError:
                parser.exit(2, "预期页码须在原稿范围内，例如 1,3-5。\n")
            report = compare(old, new, expected)
    except Exception:
        parser.exit(2, "未完成比较，请核对文件、页面尺寸及 PyMuPDF 环境。\n")
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        summary(report)
    return int(not report["passed"])


if __name__ == "__main__":
    sys.exit(main())
