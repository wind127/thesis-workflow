"""Render the actual cover and two result pages for the repository."""
from pathlib import Path
import sys

import pymupdf
from PIL import Image, ImageDraw

root = Path(sys.argv[1])
with pymupdf.open(root/"main.pdf") as doc:
    def find(caption):
        return next(p.number for p in doc if caption in "".join(p.get_text().split()))

    picks = [0,find("强长尾下各策略减去CE"),find("普通交叉熵在全量平衡")]
    canvas = Image.new("RGB",(1512,765),"#e4eeed")
    draw = ImageDraw.Draw(canvas)
    for i,k in enumerate(picks):
        x = 40+486*i
        pg = doc[k]
        pix = pg.get_pixmap(matrix=pymupdf.Matrix(2,2))
        page = Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
        page.thumbnail((456,646),Image.Resampling.LANCZOS)
        draw.rectangle((x+5,57,x+page.width+5,57+page.height),fill="#c8d8db")
        canvas.paste(page,(x,51))
        draw.rectangle((x,716,x+page.width,721),fill="#12685c" if i else "#b54325")
    canvas.save(root/"preview.png", optimize=True)
    print("preview", [i+1 for i in picks])
