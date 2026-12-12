# 学位论文实战工作流

**从一个研究问题到 85 页中文论文，完整跑一次。** 在这次人工智能研究示范中，AI 助手完成了研究设计、实验、绘图、写作、独立复算、评审修订和正式编译。你可以直接读论文，也可以在普通电脑上重跑实验，核对每次预测怎样变成图表和结论。

**[下载 85 页论文 PDF](https://raw.githubusercontent.com/wind127/thesis-workflow/main/study/showcase/thesis.pdf) · [下载可直接编译的 LaTeX 源码包](https://raw.githubusercontent.com/wind127/thesis-workflow/main/study/showcase/latex-source.zip) · [复算指南](study/README.md) · [查看 400 组结果](study/showcase/metrics.csv) · [对照审稿前后](study/showcase/review.md) · [获取完整任务书](study/goal.md)**

[![《少样本文本分类中预训练语言模型的表示适配与置信度校准研究》封面、学习曲线与可靠性曲线](study/showcase/preview.png)](study/showcase/thesis.pdf)

**[匿名克隆复测通过](study/README.md#匿名复现实测)**　从空缓存下载公开数据和模型，重新得到相同的 151.6 万次分类预测、400 组指标、85 页逐页文字和书签。

### 论文里抄错一个数字，能发现吗？

**[查看评测报告](evaluation/report.md) · [按步骤复跑](evaluation/README.md) · [阅读独立审稿意见](evaluation/peer-review.md) · [用自己的 CSV 核对正文](docs/claims.md)**

我们在副本里反转结果正负号、挪动矢量图上的点、删去正文页，再检查工具能否准确指出问题。同一批固定用例中，论文归档前的指定检查从检出 **4/23** 提升至 **23/23**，通用工具从 **8/10** 提升至 **10/10**。15 个正常对照均通过。该结果只反映这批回归样例。

装好 [Python 依赖](study/requirements.txt) 后即可离线检查发布的 PDF、源码包、图表和首页数字，无需模型或 LaTeX。

~~~shell
python -X utf8 tools/evaluate.py release
~~~

### 每种意图只有四条例句，怎样判断模型有没有进步？

《**少样本文本分类中预训练语言模型的表示适配与置信度校准研究**》用两套公开语料、四种方法、五档标注量和十次抽样检验这个问题。论文含 7 章、12 幅图、29 张表、43 条参考文献及 2 份附录。

| 四例分类的十轮均值 | 单位原型 | 岭回归 | 换用岭回归后纠正 | 同时新增错误 |
| --- | ---: | ---: | ---: | ---: |
| CLINC150 | 84.45% | 81.20% | 872 次 | 2,336 次 |
| BANKING77 | 74.16% | 71.48% | 1,444 次 | 2,271 次 |

**一项误判减少了，整个类别却更差了。** 把“播放音乐”错判成“下一首”的次数由 51 次降到 21 次，但该类判对总数也从 170 次降到 129 次。沿[第五章的逐条对照](study/manuscript/results.tex)可以查到错误去了哪里。上表次数为相同测试集十轮合计。置信度校准另外使用每类 10 条标注。

装好 [Python 依赖和 XeLaTeX](study/README.md#从空目录复算) 后，在仓库根目录运行一条命令。

~~~shell
python -X utf8 tools/workflow.py thesis local/paper
~~~

打开 `local/paper/main.pdf`。这条命令从公开输入重新编码、分类、校准、出图，生成摘要与主结果段，结合[已写好的章节](study/manuscript/)完成审查和编译。复算固定案例无需模型 API 或 GPU。要换课题，请从[研究任务书](study/goal.md)开始。示范稿供学习和复核，未经人类学术评审，不用于学位申请。

## 用在自己的论文上

从一个研究问题出发，跑实验、画图、写成段落，再拿着评审意见回到原始记录。这里整理了一篇实验型硕士论文从开题到多轮终审的工作方法，附 **9 篇指南、11 份工作表、27 组协作提示词**和一套可以在本机复算的例子。

**[从你当前的进度开始](docs/00-workflow.md) · [看一次完整演练](examples/README.md) · [直接看实验报告](examples/report/report.md) · [逐条复核 31 项写作要点](docs/writing-checklist.md)**

**[做论文实际用过哪些开源项目、技能和工具？](docs/08-tools.md)** 按十个阶段查选用原因、具体步骤、原项目链接及使用示例。也可以直接看[技能与调用示例](docs/tools-skills.md)、[实验与系统](docs/tools-experiments.md)、[实验图与可编辑插图](docs/tools-figures.md)、[写作、编译与评审](docs/tools-writing.md)。

如果你已在多个会话里做过同一项工作，可以先[合并决定和证据](docs/07-handoff.md)。要沿用较早的稿件或插图时，先[对照三份材料](docs/revision-decisions.md)，以免把后来订正的数字也改回去。

## 多判对一件，论文里可以怎么写？

在 12 件合成零件上，规则甲判对 8 件，规则乙判对 9 件。单看准确率，乙高出 8.33 个百分点。对齐每个零件的编号后，还能看到另一件事。

![合成案例。由甲改为乙，3 件从错转对，2 件从对转错。](examples/report/figure.svg)

乙纠正了 3 个错误，也引入了 2 个新错误。怎样用一张表、一幅图和一段话讲清楚这件事？如果评审追问“能否证明第二个传感器有用”，该改文字还是补实验？[演练](examples/README.md)把原始读数、两份预测、配对复算、结果段和三条评语放在一起，读者可以逐件查证。

## 运行轻量示例

使用 Python 3.10 或更高版本。核心工具只用标准库，无需 GPU、模型账号或真实研究资料。如果 Windows 终端中文显示异常，在 UTF-8 终端中将下文的 `python` 换成 `python -X utf8`。

~~~shell
git clone https://github.com/wind127/thesis-workflow.git
cd thesis-workflow
python tools/workflow.py demo local/demo
python tools/workflow.py verify local/demo
~~~

打开 `local/demo/report.md`，核对图、表与[逐件记录](examples/report/paired.csv)。第二条 Python 命令会重新计分，重建图表与报告并核对 SHA-256 清单。重复演练时用新目录，已有目录不会被覆盖。

## 把这套方法用到自己的论文

想直接开始记录，可下载[工作表](templates/)或在仓库根目录执行以下命令，在仓库旁边创建独立目录。

~~~shell
python tools/workflow.py init ../my-thesis
~~~

先打开 `../my-thesis/plan.md`，写下一个问题、已有证据和一个可能推翻结论的结果。工具只创建本地目录并复制工作表。它不会初始化远端或上传材料。已有论文可按需挑选一行开始。

| 目前的任务 | 操作指南 | 工作表 | 可复制指令 |
| --- | --- | --- | --- |
| 搭建项目，约定人和 AI 分别做什么 | [组织一次迭代](docs/00-workflow.md) | [协作约定](templates/collaboration.md) | [全部任务](prompts/) |
| 讨论选题、开题变更、前期成果与目录 | [规划和检索](docs/01-planning.md) | [计划](templates/plan.md) · [引文](templates/literature.md) | [盘点与核引](prompts/planning.md) |
| 补实验、短训选型、性能优化、全量运行、系统验证 | [实验设计与复算](docs/02-experiments.md) | [实验记录](templates/experiment.md) | [实验任务](prompts/experiments.md) |
| 从预测出图，绘制架构、单例与界面，核印刷尺寸 | [图表制作](docs/03-figures.md) | [逐图记录](templates/figure.md) | [制图与核样](prompts/figures.md) |
| 比较参考论文、分节规划、起草与最小修订 | [分节写作](docs/04-writing.md) | [小节工作表](templates/section.md) | [写作与复读](prompts/writing.md) |
| 复算主张、审核全文、处理旧版意见与分歧 | [独立评审](docs/05-review.md) | [意见与复审](templates/review.md) | [评审与改稿](prompts/review.md) |
| 从源稿编译，检查送审版，准备答辩和归档 | [正式交付](docs/06-delivery.md) | [交付清单](templates/delivery.md) | [答辩预演](prompts/review.md) |
| 跨网页、桌面端、聊天、Work 与 Codex 接续工作 | [跨会话交接](docs/07-handoff.md) | [任务](templates/handoff.md) · [单图](templates/figure-handoff.md) · [选版](templates/revision-decisions.md) | [接手与核验](prompts/handoff.md) |
| 想找某一步实际用过的项目、技能和软件 | [分阶段工具表](docs/08-tools.md) | [用合成数据试一次](docs/tools-experiments.md#从预测到系统独立核对两次) | [按技能查用法](docs/tools-skills.md) |

## 已经有实验结果或整篇稿件？

- **有两份分类预测**可按 [CSV 示例](examples/README.md)运行 `compare`。它会拒绝重复、缺失和多出的 ID，再按同一批成员计算两种方法的准确率。其他指标按自己的实验定义另行实现。
- **要确认返修针对哪版文件**可用 [snapshot.py](docs/snapshot.md)记录选定的源稿、图表、配置和 PDF，回稿后核对内容是否变化。
- **要定位可疑页面**可用 [pdf_audit.py](docs/pdf-audit.md)检查文字层、图片覆盖、字号、占位词和内部跳转。此项另需 PyMuPDF，检测结果供人工复查。
- **改稿时想找到同用途的段落**可用 [paragraphs.py](docs/paragraphs.md)查已整理的本地索引，读邻段或比较各组字数。仓库附有合成段落，能直接试用。
- **要接手一套可编辑插图**可按[单图交接指南](docs/figure-handoff.md)整理材料，用 [pptx_audit.py](docs/pptx-audit.md)找出整页图片、文字对象与组合，再抽取关键页做实际试改。
- **收到的是原页旁批**可用 [annotation_check.py](docs/annotation-check.md)对比两份 PDF，核对隐藏批注后的页面、文字、书签、链接和新增批注页。此项另需 PyMuPDF。

## 使用边界与贡献

本项目公开研究方法、教学材料和独立的 NLP 复算案例。个人论文、私有数据、原始语料、模型权重、参考原文及学校模板均不随仓库发布。合成演练数值仅作讲解，实测结果的适用范围见[实验说明](study/README.md)。涉及学校格式、匿名、成果复用和 AI 使用时，按本人适用的正式要求处理。本仓库代码与文档统一采用 [MIT 许可](LICENSE)。外链项目、技能、软件和服务各有自己的许可或使用条款。

欢迎通过 Issue 或 Pull Request 带来其他学科的工作方法、反例和可复算工具。请先看[贡献说明](CONTRIBUTING.md)，只提交有权公开的最小示例。
