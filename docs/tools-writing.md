# 从目录到原页批注，写作和终审用过哪些工具

写作时经常需要在几份材料间来回查证。目录决定标题，底稿提供原来的说法，文献和实测记录决定哪些话成立。改完后还要确认，交给评阅人的 PDF 确实来自这一版源稿。

下面按真正用到工具的环节展开。示例改用公开材料或假设文件名。标有“仓库练习”的命令使用本项目后来整理的教学工具，从 `thesis-workflow` 根目录运行。其余示例注明了需要自备的材料。

## 1　确认目录，检查正文有没有跟着变

几轮目录调整中，有讨论稿、旧目录和作者选定的 DOCX。先把每个旧标题对应到新标题，登记保留、拆分或移入的内容。定稿时用 [python-docx](https://python-docx.readthedocs.io/en/latest/) 按顺序取出确认稿里的标题，再用 [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/) 读取正式 PDF 的书签。两份列表一起看，才能发现标题相同但顺序调换、漏了一节或多出旧小节等问题。

**接入示例**　准备一份每段一个标题的 `outline.docx`，以及书签与目录同范围的 `main.pdf`。在装有 `python-docx` 和 `pymupdf` 的环境中运行下面的 Python 代码。若 DOCX 是自动目录、表格或含说明页，需先核定哪些条目参与比较。

~~~python
from difflib import unified_diff
from docx import Document
import pymupdf

expected = [p.text.strip() for p in Document("outline.docx").paragraphs if p.text.strip()]
with pymupdf.open("main.pdf") as pdf:
    actual = [title.strip() for level, title, page in pdf.get_toc()]
print("\n".join(unified_diff(expected, actual, "outline", "bookmarks", lineterm="")))
~~~

这一步只比标题文本和顺序。遇到章节编号格式差异，先核对两边的编号规则。再按父子层级点开书签，核对正文落点、绪论中的章节介绍和结构图。

## 2　核对题录，再核对引文

| 要解决的问题 | 当时的做法 | 可照做的例子 |
| --- | --- | --- |
| 文章题名、卷期和年份是否对应这条 DOI | 向 [Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) 只提交公开 DOI，保留返回的元数据。限流、无记录或缺 DOI 的条目回到出版方或原件 | 在 PowerShell 试查一篇公开论文，运行下方命令，核对返回题名与原刊 |
| 同一篇文章究竟支持哪几句话 | 给每个引文位置分别写下原文页、表号和支持范围，再从题录反查漏项 | 在自己的 TeX 工程可用下节的检索工具执行 `rg -n -F 'example2020' chapters references.bib`，把键名换成真实条目。命中注释和相似键时人工排除 |
| 编译后序号和跳转是否还放对了 | [BibLaTeX](https://ctan.org/pkg/biblatex) 注册正式文献库，[Biber](https://ctan.org/pkg/biber) 处理书目。联查源码中的键、处理后的文献记录和 PDF 链接 | 核对导言区 `\addbibresource{references.bib}`，确认模板示例库未混入。编译后从正文的 `\cite{example2020}` 所在句点进文后表，核对作者和题名 |

~~~powershell
$work = (Invoke-RestMethod 'https://api.crossref.org/works/10.1038/nature14539').message
$work | Select-Object title, DOI, volume, page
~~~

题录能对上，仍要回到文章核对论述。比如原文只报告了实验室样本，就不能把它引作现场有效的证据。把两次核对分开填入[引文工作表](../templates/literature.md)，只读到摘要的地方保留这一限制。

## 3　用参考论文规划一节，再回到底稿改原段

原工程有两套本地索引。用 PyMuPDF [提取页面文字和位置](https://pymupdf.readthedocs.io/en/latest/page.html)，回到原页校正跨页断段，记录段号、纸面页和文件页。一套索引放参考论文，先用 [ripgrep](https://github.com/BurntSushi/ripgrep) 按段落作用或规则编号搜速查表，再按段号读邻段。另一套放作者选定的底稿，用来找这次确实需要改的那几句。

另有一套**本地写作逻辑 V2.0**。实际用法是先确定本节要回答的问题，再安排哪里放图、哪里给精确值、哪里必须解释例外，最后按自己的证据成文。原工作材料未随仓库发布。可用[分节工作表](../templates/section.md)重做规划，用[写作检查表](writing-checklist.md)逐段复核。

在早期试标注中，用 ChatGPT 判断段落承担的任务，用 Python 和 PyMuPDF 整理段落，再按 [JSON Schema](https://json-schema.org/understanding-json-schema/reference/object) 检查记录结构。比如给结果段准备 `{"id":"P03","role":"结果","claim":"乙判对9件"}`，要求三个字段均为非空字符串。缺项就退回补填。即使三项齐全，仍须对照原页判断段落作用，对照逐件记录核实数值。试标注的判断也要抽查，不能据此推断完整语料的标注准确率。

**仓库练习**　从[合成段落](../examples/paragraphs.csv)查看两种写法，再读 D1 的原段和前后文。

~~~shell
python tools/paragraphs.py examples/paragraphs.csv --role 结果 --stats
python tools/paragraphs.py examples/paragraphs.csv --doc D1 --id P03 --context 1
~~~

D1 分两段写判对总数和逐件变化，D2 合成一段并给出净差。若表格已经列了 8 件和 9 件，正文可把篇幅留给 3 件纠正、2 件新增错误。比较时按[同一段落任务](paragraphs.md)合计字数，别用单段中位数代替整节预算。

## 4　在 BiWrite 看预览，从保存的主稿编译

| 环节 | 工具与实际操作 | 怎样确认 |
| --- | --- | --- |
| 选定模板 | 以 [njusttt 的固定版本](https://github.com/pasteller/njusttt/tree/eeaa5908af652ffade4eb079a4ae437fa5aa30fe)为基础做本地调整。正式稿另建 `main.tex`，用 `\input{chapters/results}` 这类命令组织章节 | 单独核对文档类、字体、图标和书目依赖。其他学校换用适用的正式模板 |
| 编辑与预览 | 在 [BiWrite](https://github.com/zzccppp/biwrite) 打开主稿工程，修改已被引用的章节并保存。原稿、不同语言的预览各用自己的辅助目录 | 曾出现预览已变而正式封面未变的情况。先比预览源与保存的主稿，再查封面分行题名和页眉实际读取的字段 |
| 正式编译 | 本地 PowerShell 脚本从主稿目录调用 [latexmk](https://ctan.org/pkg/latexmk)，项目配置指定 [XeLaTeX](https://ctan.org/pkg/xetex) 并开启 [SyncTeX](https://github.com/jlaurens/synctex) | 查编译退出状态、日志和引用。把成功生成的 PDF 与同一轮 `.synctex.gz` 配对，试从修改页跳回源文件。构建失败时保留上轮成功稿 |

**接入示例**　适用于允许单独输出目录的 XeLaTeX 工程，在自己的主稿目录运行。原工程还用本地配置隔离预览、限制正式文件的替换时机。下面只演示单次独立构建。

~~~shell
latexmk -xelatex -synctex=1 -halt-on-error -file-line-error -outdir=build/formal main.tex
pdftotext -f 1 -l 3 -layout build/formal/main.pdf -
~~~

[Poppler](https://poppler.freedesktop.org/) 的 `pdftotext` 把前三个文件页输出到终端，便于查新旧题名。再打开这份 PDF 核对换行、段间距和图字。项目里能找到 BiWrite 的编译记录，仅凭编辑器内置某个 Skill，不能断定用它改过正文。

## 5　冻结受审稿，逐项核对证据

终审使用 [thesis-review-logic 的定版代码](https://github.com/wind127/thesis-review-logic/tree/4787e10bbf45af54e2ad18d1d147b2db0ad46f0c)。它的 `thesis-review` Skill 组织审查分工，命令行工具登记文件摘要、生成待审项目并检查报告结构。前述写作逻辑只作为本地参考材料。审读和复算要另行完成。

**独立练习**　在新目录里用 Python 3.10 或更高版本运行，示例输入来自该项目自带的合成论文。

~~~shell
git clone https://github.com/wind127/thesis-review-logic.git
cd thesis-review-logic
git checkout --detach 4787e10bbf45af54e2ad18d1d147b2db0ad46f0c
python scripts/review.py prepare --project . --config config/project.example.json --out review-runs/round1
~~~

先打开 `review-runs/round1/manifest.json` 确认受审对象，再看 `review.json` 里哪些规则缺材料。换成自己的论文时，在私有目录准备配置，把 `--project` 指向论文根目录，分别列出主稿、代码、实验记录、文献和校规。为每轮指定新的输出目录。

实际评审时，一组查前后文与引文，另外分组复算实验、对照系统日志，主审合并意见并找反例。可以给审读者这样一项任务。

> 找到摘要中声称某项改动带来提升的句子。核对两种方案除了这一项还改了什么，给出表号、逐例记录和反例。若无法分离单项作用，写出证据能够支持的最小结论。只登记意见，保留受审稿。

把逐项判断和证据录入 `review.json` 后，在相同目录校验并生成报告。

~~~shell
python scripts/review.py validate --project . --run review-runs/round1
python scripts/review.py report --project . --run review-runs/round1
~~~

在上面固定版本自带的合成例子里，不填判断就直接校验，得到 38 项 `PENDING` 和 26 项 `BLOCKED`，同时 `machine_valid` 为真。这只说明记录结构通过检查，64 项仍需处理。评审结果见 `report.md` 和 `issues.csv`，按[逐项复审流程](05-review.md)跟进。

同期也把手工复核方法整理进 [thesis-review-kit](https://github.com/wind127/thesis-review-kit)。只拿到 PDF 时，可以照着[票据识别示例](https://github.com/wind127/thesis-review-kit/blob/main/examples/worked-review.md)试核一条摘要数字，登记原句、分母、表号、复算结果和修改后位置。这个配套项目便于练习五轮评审，终审用的程序是上面的 `thesis-review-logic`。

## 6　把意见贴回原页，验收批注和修订稿

原页批注由本地程序另做。在副本中给主问题、关联提示和待核项分配编号，同一问题可能出现在摘要、结果和总结三处。

1. 用 PyMuPDF 的 `page.search_for(...)` 查短语，按页码、邻句和位置消除重名，再用 `page.add_highlight_annot(...)` 标注。关闭批注重新渲染，逐页对照原件的像素、文字、链接和原有书签。
2. 用 [pypdf](https://pypdf.readthedocs.io/en/stable/) 再读一遍批注对象。例如对 `PdfReader("after.pdf").pages[0]` 的 `/Annots` 逐项解引用，核对 `/Contents` 及弹窗的 `/Parent`，避免把链接和弹窗都计成意见。另用 Poppler 抽看代表页，例如 `pdftoppm -f 3 -l 3 -png after.pdf sample`。
3. **仓库练习**　回到本仓库目录，自备一对同版 PDF 和 PyMuPDF。假设仅第 1、3 页应有新增标记，运行 `python tools/annotation_check.py local/before.pdf local/after.pdf --pages 1,3`。这个[验收工具](annotation-check.md)只做比较，不生成批注。

正式返修时，把采纳的意见写回对应章节，重新编译并保留修改前后两份完整 PDF。页码可能已经变了，按问题编号、原句和相关图表重新定位。用[版本清单](snapshot.md)记录实际交付文件，按[交付指南](06-delivery.md)逐页核样，批注副本留作内部复核。
