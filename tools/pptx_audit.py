"""只读盘点 PPTX 中的对象和图片覆盖范围，不输出幻灯片原文或资源名。"""

import argparse
import json
from pathlib import PurePosixPath
import posixpath
import sys
from urllib.parse import unquote
import xml.etree.ElementTree as ET
from zipfile import ZipFile


MAIN = "ppt/presentation.xml"
BITMAP = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tiff", ".tif", ".webp"}
VECTOR = {".emf", ".wmf", ".svg"}
LABELS = {
    "single_full_picture": "单图覆盖至少九成画布",
    "large_bitmap": "单个位图覆盖至少七成画布",
    "large_picture": "单张图片覆盖至少七成画布",
    "unmeasured": "部分图片位置待核",
    "unknown_image": "图片格式或引用待核",
    "background_image": "本页直接设置了图片背景",
    "other_objects": "存在未分类对象",
}


class Builder(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError("不支持 DTD")


class Package:
    """仅读取必要 XML。图片类型依靠引用判断，不提取媒体。"""

    def __init__(self, archive):
        self.archive = archive
        self.names = set(archive.namelist())
        if len(self.names) != len(archive.infolist()):
            raise ValueError("重复部件")
        self.budget = 128 * 1024 * 1024

    def xml(self, path):
        length = self.archive.getinfo(path).file_size
        self.budget -= length
        if length > 16 * 1024 * 1024 or self.budget < 0:
            raise ValueError("XML 超出读取上限")
        root = ET.fromstring(self.archive.read(path), parser=ET.XMLParser(target=Builder()))
        # Strict 与 Transitional 的命名空间不同。仅在已知结构内按局部名称找元素。
        for node in root.iter():
            node.tag = node.tag.rsplit("}", 1)[-1]
        return root

    def relationships(self, owner):
        folder, leaf = posixpath.split(owner)
        part = f"{folder}/_rels/{leaf}.rels"
        rels = {}
        if part not in self.names:
            return rels
        for rel in self.xml(part).findall("Relationship"):
            if rel.get("TargetMode", "Internal") != "Internal":
                continue
            target = unquote(rel.attrib["Target"])
            path = posixpath.normpath(posixpath.join(folder, target)).lstrip("/")
            if path.startswith("../") or rel.attrib["Id"] in rels:
                raise ValueError("部件关系异常")
            rels[rel.attrib["Id"]] = (rel.attrib["Type"].rsplit("/", 1)[-1], path)
        return rels


def reference(node, name):
    # p:sldId 同时带有 id 和 r:id，后者引用关系。
    return next((v for k, v in node.attrib.items() if k.endswith("}" + name)), None)


def image_type(fill, rels, names):
    # Office 常将 SVG 与兼容用的 PNG 一起存储，不能只看 PNG。
    blip = fill.find(".//svgBlip")
    if blip is None:
        blip = fill.find("blip")
    if blip is not None:
        kind, path = rels.get(reference(blip, "embed"), ("", ""))
        if kind == "image" and path in names:
            ext = PurePosixPath(path).suffix.lower()
            if ext in BITMAP:
                return "bitmap"
            if ext in VECTOR:
                return "vector"
    return "unknown"


def coverage(obj, width, height):
    """用未旋转的顶层图片框与画布的交集计算面积比。"""
    xfrm = obj.find("spPr/xfrm")
    if xfrm is None or int(xfrm.get("rot", 0)) % 21600000:
        return None
    off, ext = xfrm.find("off"), xfrm.find("ext")
    if off is None or ext is None:
        return None
    x, y = int(off.attrib["x"]), int(off.attrib["y"])
    w, h = int(ext.attrib["cx"]), int(ext.attrib["cy"])
    if min(w, h) <= 0:
        return None
    dx = max(0, min(width, x + w) - max(0, x))
    dy = max(0, min(height, y + h) - max(0, y))
    return dx * dy / (width * height)


def inspect_slide(pkg, path, number, width, height):
    slide = pkg.xml(path)
    tree = slide.find("cSld/spTree")
    if slide.tag != "sld" or tree is None:
        raise ValueError("幻灯片缺少对象树")
    rels = pkg.relationships(path)
    stats = dict(page=number, shapes=0, text_objects=0, connectors=0, groups=0, pictures=0,
                 picture_fills=0, charts=0, tables=0, other_objects=0, unmeasured_pictures=0)
    areas, bitmaps = [], []
    unknown_image = False
    leaves = 0
    stack = [(tree, False)]
    while stack:
        parent, grouped = stack.pop()
        for obj in parent:
            if obj.tag in {"nvGrpSpPr", "grpSpPr", "extLst"}:
                continue
            if obj.tag == "grpSp":
                stats["groups"] += 1
                stack.append((obj, True))
                continue
            leaves += 1
            if any((t.text or "").strip() for t in obj.findall(".//txBody//t")):
                stats["text_objects"] += 1
            if obj.tag == "sp":
                stats["shapes"] += 1
            elif obj.tag == "cxnSp":
                stats["connectors"] += 1
            elif obj.tag == "pic":
                stats["pictures"] += 1
            elif obj.tag == "graphicFrame" and obj.find(".//chart") is not None:
                stats["charts"] += 1
            elif obj.tag == "graphicFrame" and obj.find(".//tbl") is not None:
                stats["tables"] += 1
            else:
                stats["other_objects"] += 1

            fill = obj.find("blipFill" if obj.tag == "pic" else "spPr/blipFill")
            if obj.tag != "pic":
                if fill is None:
                    continue
                stats["picture_fills"] += 1
            kind = image_type(fill, rels, pkg.names) if fill is not None else "unknown"
            unknown_image |= kind == "unknown"
            ratio = None if grouped else coverage(obj, width, height)
            if ratio is None:
                stats["unmeasured_pictures"] += 1
            else:
                areas.append(ratio)
                if kind == "bitmap":
                    bitmaps.append(ratio)

    large_bitmap = max(bitmaps, default=0) >= 0.70
    checks = {
        "single_full_picture": leaves == 1 and max(areas, default=0) >= 0.90,
        "large_bitmap": large_bitmap,
        "large_picture": not large_bitmap and max(areas, default=0) >= 0.70,
        "unmeasured": stats["unmeasured_pictures"] > 0,
        "unknown_image": unknown_image,
        "background_image": slide.find("cSld/bg/bgPr/blipFill") is not None,
        "other_objects": stats["other_objects"] > 0,
    }
    stats["max_picture_pct"] = round(max(areas) * 100, 2) if areas else None
    stats["max_bitmap_pct"] = round(max(bitmaps) * 100, 2) if bitmaps else None
    stats["flags"] = [key for key, active in checks.items() if active]
    return stats


def audit(path):
    with ZipFile(path) as archive:
        pkg = Package(archive)
        root = pkg.xml(MAIN)
        size = root.find("sldSz")
        if root.tag != "presentation" or size is None:
            raise ValueError("缺少画布")
        width, height = int(size.attrib["cx"]), int(size.attrib["cy"])
        if min(width, height) <= 0:
            raise ValueError("画布尺寸无效")
        rels = pkg.relationships(MAIN)
        pages = []
        for index, entry in enumerate(root.findall("sldIdLst/sldId"), 1):
            kind, slide = rels[reference(entry, "id")]
            if kind != "slide":
                raise ValueError("幻灯片引用无效")
            pages.append(inspect_slide(pkg, slide, index, width, height))
        if not pages:
            raise ValueError("没有可查页")
    return {"total_pages": len(pages), "flagged_pages": sum(bool(p["flags"]) for p in pages),
            "pages": pages}


class PrivateParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(2, "参数无效，请核对路径引号和选项。\n")


def main(argv=None):
    parser = PrivateParser(prog="pptx_audit.py", description=__doc__, allow_abbrev=False)
    parser.add_argument("pptx", help="本地 PPTX 文件")
    parser.add_argument("--json", action="store_true", help="输出完整统计")
    args = parser.parse_args(argv)
    try:
        report = audit(args.pptx)
    except Exception:
        # 避免底层异常回显文件名、关系目标或 XML 文本。
        parser.exit(2, "无法完整读取 PPTX。请检查格式、内部引用、加密状态与 XML 大小。\n")
    if args.json:
        print(json.dumps(report, indent=2))
        return
    print(f"共 {report['total_pages']} 页，{report['flagged_pages']} 页有核查提示。")
    for p in report["pages"]:
        note = "、".join(LABELS[k] for k in p["flags"])
        print(f"第 {p['page']} 页　形状 {p['shapes']}，含文字 {p['text_objects']}，"
              f"连接符 {p['connectors']}，组合 {p['groups']}，图片 {p['pictures']}，"
              f"图片填充 {p['picture_fills']}，图表 {p['charts']}，表格 {p['tables']}　{note}")


if __name__ == "__main__":
    main()
