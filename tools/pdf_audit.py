"""只读筛查 PDF。报告仅含计数、页码、测量值和固定的标记。"""

import argparse
import json
import math
import re
import statistics
import sys

try:
    import pymupdf as pdf
except ImportError:
    pdf = None


PLACEHOLDER = re.compile(r"(?<![A-Za-z])(?:TODO|FIXME|TBD)(?![A-Za-z])|待补|待核|占位|\?\?|？？", re.I)
LABELS = {
    "possible_blank": "疑似空白",
    "no_text": "无可提取文字",
    "large_image": "单张图像覆盖至少九成页面",
    "small_text": "有小字",
    "placeholder": "疑似占位词",
    "link_target": "内部链接页码异常",
}


def page_numbers(spec, total):
    """解析从 1 起算的页码。先验证范围，再展开，避免悄悄截断。"""
    if spec is None:
        return range(1, total + 1)
    numbers = set()
    for item in spec.split(","):
        match = re.fullmatch(r"([0-9]+)(?:-([0-9]+))?", item.strip())
        if not match:
            raise ValueError
        first = int(match[1])
        last = int(match[2] or match[1])
        if not 1 <= first <= last <= total:
            raise ValueError
        numbers.update(range(first, last + 1))
    return sorted(numbers)


def internal(destination):
    # 直接页跳转与通过文档命名目标间接跳转均需检查。
    return destination.get("kind") in (pdf.LINK_GOTO, pdf.LINK_NAMED)


def bad_target(destination, total):
    target = destination.get("page")
    return not isinstance(target, int) or not 0 <= target < total


def inspect_page(page, threshold):
    # 只提取文字和图像的几何信息，不将图像像素写入报告。
    flags = pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES
    sizes = []
    chars = hits = 0
    for block in page.get_text("dict", flags=flags)["blocks"]:
        for line in block.get("lines", []):
            text = "".join(span["text"] for span in line["spans"])
            chars += len("".join(text.split()))
            hits += len(PLACEHOLDER.findall(text))
            sizes.extend(span["size"] for span in line["spans"] if span["text"].strip())

    images = page.get_image_info()
    # 图像边界使用未旋转坐标，页面边界须转换到同一坐标系。
    frame = page.rect * page.derotation_matrix
    largest = max(((pdf.Rect(i["bbox"]) & frame).get_area() for i in images), default=0)
    coverage = largest / frame.get_area() if frame.get_area() else 0
    all_links = page.get_links()
    links = [link for link in all_links if internal(link)]
    broken = sum(bad_target(link, page.parent.page_count) for link in links)
    small = sum(size < threshold for size in sizes)
    checks = {
        "possible_blank": not chars and not images and not page.get_drawings(),
        "no_text": not chars,
        "large_image": coverage >= 0.90,
        "small_text": small > 0,
        "placeholder": hits > 0,
        "link_target": broken > 0,
    }
    return {
        "page": page.number + 1,
        "characters": chars,
        "text_spans": len(sizes),
        "min_pt": round(min(sizes), 2) if sizes else None,
        "median_pt": round(statistics.median(sizes), 2) if sizes else None,
        "small_spans": small,
        "placeholder_hits": hits,
        "images": len(images),
        "largest_image_pct": round(coverage * 100, 2),
        "total_links": len(all_links),
        "internal_links": len(links),
        "uri_links": sum(item["kind"] == pdf.LINK_URI for item in all_links),
        "invalid_internal_links": broken,
        "flags": [key for key, active in checks.items() if active],
    }


def audit(doc, numbers, threshold):
    bookmarks = doc.get_toc(simple=False)
    invalid = [
        index for index, entry in enumerate(bookmarks, 1)
        if internal(entry[3]) and bad_target(entry[3], doc.page_count)
    ]
    pages = [inspect_page(doc[number - 1], threshold) for number in numbers]
    return {
        "total_pages": doc.page_count,
        "bookmarks": len(bookmarks),
        "invalid_internal_bookmarks": invalid,
        "threshold_pt": threshold,
        "checked_pages": len(pages),
        "flagged_pages": sum(bool(page["flags"]) for page in pages),
        "total_links": sum(page["total_links"] for page in pages),
        "internal_links": sum(page["internal_links"] for page in pages),
        "uri_links": sum(page["uri_links"] for page in pages),
        "pages": pages,
    }


def print_summary(report):
    print(f"检查 {report['checked_pages']}/{report['total_pages']} 页，"
          f"{report['flagged_pages']} 页待复核。全文书签 {report['bookmarks']} 个，"
          f"所查页链接 {report['total_links']} 个，含内部链接 {report['internal_links']} 个、"
          f"URI 链接 {report['uri_links']} 个。")
    if report["invalid_internal_bookmarks"]:
        print("需核对目标页的书签序号", report["invalid_internal_bookmarks"])
    for page in report["pages"]:
        if page["flags"]:
            issues = "、".join(LABELS[k] for k in page["flags"])
            print(f"PDF 第 {page['page']} 页　{issues}")


class PrivateParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse 的默认错误会原样打印误放在字号等选项后的文件名。
        self.print_usage(sys.stderr)
        self.exit(2, "请检查文件路径引号、页码和字号参数。\n")


def main(argv=None):
    parser = PrivateParser(prog="pdf_audit.py", description=__doc__, allow_abbrev=False)
    parser.add_argument("pdf", help="本地 PDF 文件")
    parser.add_argument("--pages", help="文件页码，例如 1,3-5")
    parser.add_argument("--min-font", type=float, default=8.0, help="小字提示阈值，默认 8 pt")
    parser.add_argument("--json", action="store_true", help="向标准输出写出每个所查页的统计")
    args = parser.parse_args(argv)
    if not math.isfinite(args.min_font) or args.min_font <= 0:
        parser.exit(2, "字号阈值必须为正的有限数。\n")
    if pdf is None:
        parser.exit(2, "缺少可选依赖 PyMuPDF，请阅读 docs/pdf-audit.md。\n")
    # 不回显底层库可能带有文件名、路径或文档内容的诊断。
    pdf.TOOLS.mupdf_display_errors(False)
    pdf.TOOLS.mupdf_display_warnings(False)
    try:
        with pdf.open(args.pdf) as doc:
            if not doc.is_pdf or doc.needs_pass:
                parser.exit(2, "需要未加密、可读取的 PDF。\n")
            try:
                numbers = page_numbers(args.pages, doc.page_count)
            except ValueError:
                parser.exit(2, f"页码必须在 1 到 {doc.page_count} 之间，格式如 1,3-5。\n")
            report = audit(doc, numbers, args.min_font)
    except Exception:
        parser.exit(2, "PDF 读取或解析失败，请检查文件与 PyMuPDF 环境。\n")
    if args.json:
        print(json.dumps(report, indent=2, allow_nan=False))
    else:
        print_summary(report)


if __name__ == "__main__":
    main()
