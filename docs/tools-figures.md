# 论文插图用过哪些工具

按你手里的材料选一段。这里记录了不同轮次的实际做法。示例换成了[合成零件](../examples/README.md)，可单独练习。实验图 F1 解释换规则后谁判对了，方法图 M1 解释零件怎样得到判定。作图时用到的 academic-plotting、nature-figure、paper-figure 等见[技能用法](tools-skills.md)。

## 1　从预测生成实验图和三线表

原项目先从逐条预测和训练历史提取一份数据快照，再用 [Matplotlib](https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.savefig.html) 画共享坐标的比较图，同时写出用 [booktabs](https://ctan.org/pkg/booktabs) 排版的 LaTeX 表。图例遮住标记时，只要改第二步。样本成员变了，就回到第一步重算。

下面从仓库根目录读[配对记录](../examples/report/paired.csv)，画出错转对和对转错两组。先在自己的 Python 环境安装 `python -m pip install matplotlib`，将代码保存到本地文件后运行。选一个尚无 `F1.pdf` 的工作目录，或改用新的输出名。

~~~python
from collections import Counter
import csv
import matplotlib.pyplot as plt

with open("examples/report/paired.csv", encoding="utf-8", newline="") as src:
    rows = list(csv.DictReader(src))
assert len({r["id"] for r in rows}) == len(rows) == 12
counts = Counter((r["A"] == r["label"], r["B"] == r["label"]) for r in rows)
gains, losses = counts[False, True], counts[True, False]
a = counts[True, True]
print(r"\toprule Rule & Correct & Total \\ \midrule")
print(f"A & {a + losses} & {len(rows)}", r"\\")
print(f"B & {a + gains} & {len(rows)}", r"\\ \bottomrule")

plt.rcParams["pdf.fonttype"] = 42
fig, ax = plt.subplots(figsize=(4, 1.65), layout="constrained")
bars = ax.barh(["Wrong to right", "Right to wrong"], [gains, losses],
               color=["#17567B", "#838383"])
ax.invert_yaxis()
ax.set(xlabel="Parts (A to B)", xlim=(0, max(gains, losses) + 1))
ax.bar_label(bars, padding=3)
with open("F1.pdf", "xb") as dest:
    fig.savefig(dest, format="pdf")
plt.close(fig)
~~~

应读出 3 件改善、2 件退步，表中甲乙各判对 8 件和 9 件。打印的表行放入 `\begin{tabular}{lrr}` 与 `\end{tabular}` 之间，导言区加载 `\usepackage{booktabs}`。图注说明只画改变对错的零件。仓库自带的 [SVG](../examples/report/figure.svg) 由标准库工具生成，和这个 PDF 例子可交叉检查。

## 2　从规则画出方法图

原稿中有一批机制图使用 [TikZ](https://ctan.org/pkg/pgf) 和共享样式排版，以便统一更新箭头、字体与线宽。单图使用 [standalone](https://ctan.org/pkg/standalone) 文档类，通过 [XeLaTeX](https://ctan.org/pkg/xetex) 生成单页 PDF。下面是 M1 的两条判定路径。将内容存为 `M1.tex`，在装有这些包的 TeX 环境执行 `xelatex -interaction=nonstopmode -halt-on-error M1.tex`。

~~~tex
\documentclass[tikz,border=3mm]{standalone}
\begin{document}
\begin{tikzpicture}[every node/.style={draw,rounded corners,inner sep=4pt}]
  \node (a) at (0,1) {$x$};
  \node (b) at (0,-1) {$x,y$};
  \node (ra) at (3,1) {A: $x\geq5$};
  \node (rb) at (3,-1) {B: $x+y\geq10$};
  \node (pa) at (6,1) {$\hat c_A$};
  \node (pb) at (6,-1) {$\hat c_B$};
  \node (s) at (8,0) {Score};
  \node (t) at (8,-1.5) {Label};
  \draw[->] (a) -- (ra);
  \draw[->] (b) -- (rb);
  \draw[->] (ra) -- (pa);
  \draw[->] (rb) -- (pb);
  \draw[->] (pa) -- (s);
  \draw[->] (pb) -- (s);
  \draw[->] (t) -- (s);
\end{tikzpicture}
\end{document}
~~~

检查 P11。两路用同一件零件的读数 `x=4, y=6`，甲判不合格，乙判合格。参考标签只进入评分框。图中两个带帽符号表示预测类别。

还有一张独立审阅稿保留了 [draw.io](https://www.drawio.com/doc/faq/connectors) 和 SVG 两个入口。前者便于验证端口绑定，例如拖动评分框，观察三条输入是否跟随。后者便于逐个检查文字对象和路径。当时为这张 SVG 写了专用转换脚本，用 [fontTools](https://fonttools.readthedocs.io/en/latest/svgLib/path/index.html) 解析路径，再用 [ReportLab](https://docs.reportlab.com/reportlab/userguide/ch2_graphics/) 按实际图宽绘制矢量 PDF。例如将折线路径的移动、直线操作映射到 PDF 路径，单独绘制文字，再验证标签能否检索。遇到其他 SVG 特性要另查转换效果。

## 3　找构图参考，再交可编辑 PPTX

原项目用[顶会主图库](https://github.com/qwdwqfwq/topconf-paper-figure-gallery)及其中的 FigureForge 做过两件事。先按结构检索构图，观察相同对象怎样跨面板保持编号。再按自己的方法重画 SVG，转换为可分开修改的文本框和几何形状。参考图只用于分析布局。

**在本地试一次检索。** 从固定版本取 [retrieval.mjs](https://github.com/qwdwqfwq/topconf-paper-figure-gallery/blob/52f0bb05681c49798af2d05795b029023827fcae/forge/retrieval.mjs) 和同版本 [forge/data](https://github.com/qwdwqfwq/topconf-paper-figure-gallery/tree/52f0bb05681c49798af2d05795b029023827fcae/forge/data) 下的 `figures.json`、`ids.json`、`bm25.json`，四个文件放在同一个练习目录。图目要用 `forge/data` 版本才能和索引对齐。将下列代码另存为 `find.mjs`，在该目录使用 [Node.js](https://nodejs.org/api/fs.html) 执行 `node find.mjs`。这一步仅做本地词项检索。

~~~js
import { readFileSync } from "node:fs";
import { buildIndex, prepareQuery, rank } from "./retrieval.mjs";
const read = file => JSON.parse(readFileSync(file, "utf8"));
const figs = read("figures.json"), ids = read("ids.json");
if (figs.length !== ids.length) throw Error("Check index version");
const index = buildIndex({ figs, ids, bm: read("bm25.json") });
const query = prepareQuery("dual branch classification comparison", index.idf);
const all = ids.map((_, i) => i), zeros = ids.map(() => 0);
for (const { i } of rank(index, query, all, zeros, zeros).slice(0, 3)) {
  console.log(ids[i], figs[i].title);
}
~~~

**导出后检查哪些对象。** 当时用本地脚本调用 FigureForge 的 SVG 解析和[原生 PPTX 导出模块](https://github.com/qwdwqfwq/topconf-paper-figure-gallery/blob/52f0bb05681c49798af2d05795b029023827fcae/forge/editable-native.mjs)，额外处理了虚线间距和东亚字体。上面的检索示例只输出候选题名。可在自己的演示文稿中按[单图交接单](figure-handoff.md)重建 M1，试改单个阈值、挪动一个节点、核对箭头端点，灰度查看两条路径是否仍可区分。

原项目有一版图册由 [PowerPoint 导出 PDF](https://support.microsoft.com/en-us/office/save-powerpoint-presentations-as-pdf-files-9b5c786b-9c6e-4fe6-81f6-9372f77c47c8)，按页裁去外围空白，保留少量余边，再逐页放入正文。后来有一轮只精修了 PPTX，做了对象检查和渲染，未在桌面 PowerPoint 核验，也未替换论文图源。这两版要分别登记。接手时可用本仓库另写的 [PPTX 盘点工具](pptx-audit.md)筛查，再记录实际试改结果。

### 另一种交付方式，用原生对象重画

另一次可编辑图册的交付记录明确写到用 [PptxGenJS](https://github.com/gitbrent/PptxGenJS) 重建结构，用 [Tabler Icons](https://github.com/tabler/tabler-icons) 的 SVG 路径制作矢量图标。这里依据该轮交付说明整理，未重新打开那轮所有附件。不要把这一轮的实现推到其他图册上。

| 这一步要解决什么 | 怎么做 | 以 M1 为例 |
| --- | --- | --- |
| 文字需要单改 | 分开创建文本和图形，保留未合并的源稿 | 只改甲的阈值，乙的位置和数值应保持不变 |
| 符号需要统一 | 用同一套矢量图标，登记来源和许可。在接收软件里试改填充、描边和子路径 | 可用 [database.svg](https://github.com/tabler/tabler-icons/blob/main/icons/outline/database.svg) 表示存档，旁边另放可编辑的“逐件记录”。只插入一张 SVG 时，先检查能否逐个编辑内部对象 |
| 初稿信息挤成一团 | 借鉴 [PaperBanana](https://github.com/dwzhu-pku/PaperBanana) 的参考图选择、内容规划、绘制、审查顺序，以及 [scientific-schematics](https://github.com/K-Dense-AI/scientific-agent-skills/blob/main/skills/scientific-schematics/SKILL.md) 的制图检查方法 | 先在纸面分开输入、规则和计分，再逐条追箭头。发现标签连到了预测分支，就退回改图。这轮只借鉴方法，未运行两者的完整生成服务 |

**练习一处可编辑的标注。** 在装有 Node.js 和 npm 的空练习目录执行 `npm install pptxgenjs@4.0.1`，把下面内容保存为 `label.cjs`，再执行 `node label.cjs`。这段只生成两个文本对象，不需要下载图标。

~~~js
const pptxgen = require("pptxgenjs");
const { existsSync } = require("node:fs");
if (existsSync("rules.pptx")) throw new Error("Use a fresh directory");
const deck = new pptxgen();
const page = deck.addSlide();
["A   x ≥ 5", "B   x + y ≥ 10"].forEach((text, i) => {
  page.addText(text, { x: 1, y: 1 + i, w: 5, h: 0.65,
    fontSize: 24, color: "17567B", fill: { color: "EFF6FA" } });
});
deck.writeFile({ fileName: "rules.pptx" }).catch(err => {
  console.error(err);
  process.exitCode = 1;
});
~~~

打开 `rules.pptx`，把第一行的 5 改为 6，另存副本后重开，检查第二行是否仍是 10。可从本仓库根目录运行 `python tools/pptx_audit.py rules.pptx`，将文件名换成实际路径，核对本例有一页、两个文字对象。对象数只能用于筛查。交付前还要检查当前软件的字体替换和导出效果。

## 4　从成稿反查字体、图框与页码

| 需要回答的问题 | 实际用过的工具和操作 | 复核示例 |
| --- | --- | --- |
| 正文里印出来多大 | [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/page.html) 获取图框内的文字和渲染图 | 用 `page.get_text("dict", clip=rect)` 取字符片段的 `size`，按图例、正文、下标分开看。无文字层时看实样 |
| 图边有没有裁掉 | [Pillow](https://pillow.readthedocs.io/en/stable/reference/ImageChops.html) 对白底渲染图取差值和包围框 | 在白底 RGB 预览图上用 `ImageChops.difference(image, white).getbbox()` 找墨迹范围。若贴裁切边界，退回更大的区域核对 |
| 摘出的章节是否仍与整本一致 | [pypdf](https://pypdf.readthedocs.io/en/stable/modules/PdfReader.html) 通过章节目标定位页段，[pypdfium2](https://pypdfium2.readthedocs.io/en/stable/python_api.html) 同倍率渲染整本与摘页 | 比较同页的 `page.render(scale=1.35).to_pil()` 尺寸和像素。页码从当前版本重新取，另查书签和链接 |

最后按[印刷复核步骤](03-figures.md)把正式页码、印宽、核验方式和范围写入[逐图记录](../templates/figure.md)。保留每张图对应的可编辑源、单图导出件和入稿后的整页校样。
