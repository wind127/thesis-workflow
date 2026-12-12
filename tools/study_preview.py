"""Render three actual manuscript pages on one sheet for the repository."""
from pathlib import Path
import argparse
import pymupdf as pdf


def preview(source, target):
    if target.exists() or target.suffix.lower() != ".png":
        raise ValueError("请指定新的 PNG 文件")
    with pdf.open(source) as doc, pdf.open() as layout:
        indices = [0]
        for anchor in ("Support examples per class", "Accuracy in bin"):
            indices.append(next(p.number for p in doc if anchor in p.get_text()))
        sheet = layout.new_page(width=1344, height=660)
        sheet.draw_rect(sheet.rect, color=None, fill=(.90, .93, .94))
        for i, index in enumerate(indices):
            x = 29+i*438
            rect = pdf.Rect(x, 33, x+410, 613)
            for offset, opacity in [(8,.04),(5,.07),(2,.13)]:
                sheet.draw_rect(rect+(offset,offset,offset,offset), color=None,
                                fill=(.08,.16,.24), fill_opacity=opacity)
            sheet.draw_rect(rect, color=None, fill=(1,1,1))
            sheet.show_pdf_page(rect, doc, index)
        sheet.get_pixmap(matrix=pdf.Matrix(1.4,1.4)).save(target)
        print("PDF pages", [i+1 for i in indices])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pdf",type=Path)
    cli.add_argument("png",type=Path)
    args = cli.parse_args()
    preview(args.pdf, args.png)
