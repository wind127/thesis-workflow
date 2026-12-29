# 学位论文实战工作流

[English](README.md) · **简体中文** · [快速开始](#快速开始) · [看改稿前后](editions/README.md) · [用在自己的论文上](#用在自己的论文上) · [安装可选 Skill](docs/skill.md)

**宏平均 F1 只差 0.26 个百分点，两种方法却有 8,814 次预测不一致。**

研究生写结果分析时，怎样把一张表写成有证据的段落？跟着两篇各 85 页的中文示范论文，从逐条预测追到图表、正文和审稿意见。两篇均附英文摘要、可编辑的 XeLaTeX 源码和复核步骤。

[![长尾图像分类论文封面、逐轮效果和等总量对照](editions/vision/preview.png)](editions/vision/thesis.pdf)

**[翻到 PDF 第 46–47 页](editions/vision/thesis.pdf)（正文第 40–41 页）。** ResNet-18 在 CIFAR-100 强长尾条件下用同一批测试图像跑了五轮。把分歧逐条拆开，1,953 次仅加权判对，2,041 次仅重采样判对，另有 **4,820 次两者都错**。[看这三段怎样组织证据](docs/long-form.md)

## 快速开始

**一键部署 Prompt**　发给能在本机执行命令的 AI 助手。

```text
请按 https://github.com/wind127/thesis-workflow 的快速开始在本机新建私有课题工作区，核对全部 14 项写作任务，返回工具仓库和 plan.md 的路径，不查找、读取或上传个人稿件。
```

### 建立自己的课题工作区

手动操作只需 Git 和 Python 3.10+，请从本机的空白私有目录开始。规划课题无需 LaTeX、模型或密钥。

```shell
git clone https://github.com/wind127/thesis-workflow.git
cd thesis-workflow
python -X utf8 tools/workflow.py init ../my-thesis
python -X utf8 tools/workflow.py brief
```

**验证结果。** 终端应列出“章首”“结果分析”等 14 项写作任务。在当前的 `thesis-workflow/` 目录中打开 **`../my-thesis/plan.md`**。新工作区与工具仓库同级，还包含 `section.md`、`AGENTS.md` 和 `writing-checklist.md`。如果 `../my-thesis` 已存在，请为新工作区另取目录名。

在计划表中写下研究问题、已有证据和一个可能推翻判断的结果。已有稿件可按[迁移说明](docs/04-writing.md#已有工作区怎样采用这些规则)选择要用的工作表。需要 Codex 技能时再按[安装说明](docs/skill.md)启用。

已有结果分析初稿时，可在仓库根目录打印复核清单。

```bash
python -X utf8 tools/workflow.py brief "结果分析" --mode "复核"
```

首行应为 `# 复核 · 结果分析`。命令只打印中文清单，不会读写稿件。`brief` 后填任务原名，省略时列出全部 14 项。`--mode` 支持 `起草`（默认）、`改稿` 和 `复核`。

## 五分钟试跑

可选。在工具仓库根目录运行合成能耗算例，用解析解核对计算和报告。

```shell
python -X utf8 tools/project.py examples/mini-study/project.json local/first
python -X utf8 tools/project.py examples/mini-study/project.json local/first --resume
```

打开 `local/first/report.md`，解析积分应为 **104.000 Wh**。第二次执行会核对输入和已有结果，跳过计算与写报告，只重跑最后的检查。终端应显示“已核对 8 次积分及对应的报告偏差”。

## 两篇示范论文与可编辑源码

| 选择一篇看实测 | 修订稿 | 修订源码与原实验 | 原版评审 |
|---|---|---|---|
| **计算机视觉**　少数类别识别不好，只是训练图像太少吗？ | [85 页 PDF](https://raw.githubusercontent.com/wind127/thesis-workflow/main/editions/vision/thesis.pdf) | [源码 ZIP](https://raw.githubusercontent.com/wind127/thesis-workflow/main/editions/vision/latex-source.zip) · [480 组结果](vision/showcase/metrics.csv) · [从图片重建原版](vision/README.md) | [盲测与复审](evaluation/vision/README.md) |
| **自然语言处理**　每类只有四条例句，模型有多可靠？ | [85 页 PDF](https://raw.githubusercontent.com/wind127/thesis-workflow/main/editions/study/thesis.pdf) | [源码 ZIP](https://raw.githubusercontent.com/wind127/thesis-workflow/main/editions/study/latex-source.zip) · [400 组结果](study/showcase/metrics.csv) · [从文本重建原版](study/README.md) | [评测与修订](evaluation/report.md) |

**从手头的问题开始**

- **只有一张结果表，写不成一节**　[看一节的论证和图表怎么排](docs/long-form.md)，再用[八项量表](evaluation/writing/reading.md)复查。
- **导师让补实验，不确定该控制什么**　[看等总量对照](#少数类别识别不好只是训练图像太少吗)，看怎样区分样本总量与类别分配的影响。
- **已有研究脚本和稿件**　[接入自己的课题](docs/project.md)，按[分阶段工具表](docs/08-tools.md)挑选检查。

修订稿沿用原实验。重建指南和 [v1.0.0](https://github.com/wind127/thesis-workflow/releases/tag/v1.0.0) 指纹对应原版。[核对原版附件](evaluation/vision/reproduction.md#附件指纹) · [查看 14 道换题测试与长文对读](evaluation/writing/README.md) · [MIT](LICENSE)

两次研究的选题拆解、程序编写、文献阅读、写作和评审由 AI 助手在任务中完成。仓库命令会重新计算实验并编译已经写好的章节。**换题仍需为新问题设计实验和撰写正文。** 稿件供学习与复核，没有学位授予或人类评委背书。

## 少数类别识别不好，只是训练图像太少吗？

如果训练预算只有 **12,406 张图像**，是总量不足，还是名额分配影响了得分？初稿把这两个因素混在一起。评阅后，AI 助手增加了 40 个新的训练对照。以 CIFAR-10 上的冻结 ResNet-18 表征为例，保持普通交叉熵和更新次数相同，按近均衡方式分配名额时宏 F1 为 **81.66%**，按 100 倍长尾分配时为 **63.65%**。这是同预算下的五轮均值，分配改变也会更换部分训练图像。[附录 C 的实验设计](vision/book/matched-study.tex) · [逐轮复算数据](vision/showcase/extension.json)

另一个发现来自核对原始像素。CIFAR-100 官方测试集中，10 条与训练池重合，另有两对相同图像对应不同标签。剔除全部 14 条后，主要比较方向仍成立。[独立复核与限制](evaluation/vision/method-review.md)

**遮掉中文摘要的页眉，为什么还能通过检查？** 正文中还留着同名的章标题。独立 AI 测试者事先封存了 18 个故障和 5 个正常操作。首轮检出 17 个故障，漏掉了这处页眉。改为分别检查页眉与章标题的位置后，同一组故障检出 18 个。两轮各 5 个正常操作均通过。[逐项记录与七维审阅](evaluation/vision/README.md)

**[原版匿名重建通过](evaluation/vision/reproduction.md)**　视觉案例在新克隆中从四份原始输入重新编码和训练。主实验与补充对照共 520 万个预测位置逐一相同，85 页文字、书签与 120 dpi 渲染均一致。

在 Python 3.12 虚拟环境中安装下列两个包后，就能离线核对仓库内的图像分类结果，重放上文的故障与正常对照。另见[本地检查方法](CONTRIBUTING.md#本地检查)。

~~~shell
python -m pip install numpy==1.26.4 PyMuPDF==1.25.5
python -X utf8 vision/check.py vision/showcase
python -X utf8 evaluation/vision/replay.py
~~~

## 少样本文本分类示范

[复算指南](study/README.md) · [对照审稿前后](study/showcase/review.md) · [获取完整任务书](study/goal.md)

[![《少样本文本分类中预训练语言模型的表示适配与置信度校准研究》封面、学习曲线与可靠性曲线](editions/study/preview.png)](editions/study/thesis.pdf)

**[原版匿名克隆复测通过](study/README.md#匿名复现实测)**　从空缓存下载公开数据和模型，重新得到相同的 151.6 万次分类预测、400 组指标、85 页逐页文字和书签。

### 论文里抄错一个数字，能发现吗？

**[查看评测报告](evaluation/report.md) · [按步骤复跑](evaluation/README.md) · [阅读独立审稿意见](evaluation/peer-review.md) · [用自己的 CSV 核对正文](docs/claims.md)**

我们在副本里反转结果正负号、挪动矢量图上的点、删去正文页，再检查工具能否准确指出问题。同一批固定用例中，论文归档前的指定检查从检出 **4/23** 提升至 **23/23**，通用工具从 **8/10** 提升至 **10/10**。15 个正常对照均通过。该结果只反映这批回归样例。

先用标准库对照 [400 组指标](study/showcase/metrics.csv)，核对首页和论文中的数字。

~~~shell
python -X utf8 tools/claims.py evaluation/claims.json --root .
~~~

装好 [Python 依赖](study/requirements.txt) 后即可离线检查发布的 PDF、源码包、图表、首页数字与两篇修订稿，无需模型或 LaTeX。

~~~shell
python -m pip install -r study/requirements.txt
python -X utf8 tools/evaluate.py release
python -X utf8 tools/edition.py check
~~~

### 每种意图只有四条例句，怎样判断模型有没有进步？

《**少样本文本分类中预训练语言模型的表示适配与置信度校准研究**》用两套公开语料、四种方法、五档标注量和十次抽样检验这个问题。论文含 7 章、12 幅图、29 张表、43 条参考文献及 2 份附录。

| 四例分类的十轮均值 | 单位原型 | 岭回归 | 换用岭回归后纠正 | 同时新增错误 |
| --- | ---: | ---: | ---: | ---: |
| CLINC150 | 84.45% | 81.20% | 872 次 | 2,336 次 |
| BANKING77 | 74.16% | 71.48% | 1,444 次 | 2,271 次 |

**一项误判减少了，整个类别却更差了。** 把“播放音乐”错判成“下一首”的次数由 51 次降到 21 次，但该类判对总数也从 170 次降到 129 次。沿[第五章的逐条对照](editions/study/manuscript/results.tex)可以查到错误去了哪里。上表次数为相同测试集十轮合计。置信度校准另外使用每类 10 条标注。

装好 [Python 依赖和 XeLaTeX](study/README.md#从空目录复算) 后，在仓库根目录运行一条命令。

~~~shell
python -X utf8 tools/workflow.py thesis local/paper
~~~

打开 `local/paper/main.pdf`。这条命令从公开输入重新编码、分类、校准、出图，生成摘要与主结果段，结合[已写好的章节](study/manuscript/)完成审查和编译。复算固定案例无需模型 API 或 GPU。要换课题，请按[项目接入指南](docs/project.md)配置新的实验与写作步骤。示范稿供学习和复核，未经人类学术评审，不用于学位申请。

## 用在自己的论文上

**[默认写作约定](docs/writing-standard.md) · [一节中文论文怎样写](docs/draft-to-section.md) · [31 项复核清单](docs/writing-checklist.md)**

已有底稿时，先查原段和上下文，保留仍然准确的原句。新写时，先确定本节承接哪个问题、图表或公式提供什么证据、这一节能得到什么判断。项目按 14 类任务分别给出起草、改稿和只读复核指令。

~~~shell
python -X utf8 tools/workflow.py brief
python -X utf8 tools/workflow.py brief 章首
python -X utf8 tools/workflow.py brief 结果分析 --mode 改稿
python -X utf8 tools/workflow.py brief 本章小结 --mode 复核
~~~

`brief` 只读取仓库里的公开规则并把指令打印到终端，无需提交论文、联网或调用模型。可以把选中的指令交给获准处理材料的写作助手。

从开题到终审，仓库提供 **9 篇指南、11 份工作表、27 组协作提示词**和一套可以在本机复算的例子。

**[从你当前的进度开始](docs/00-workflow.md) · [看一次完整演练](examples/README.md) · [直接看实验报告](examples/report/report.md) · [逐条复核 31 项写作要点](docs/writing-checklist.md)**

**[做论文实际用过哪些开源项目、技能和工具？](docs/08-tools.md)** 按十个阶段查选用原因、具体步骤、原项目链接及使用示例。也可以直接看[技能与调用示例](docs/tools-skills.md)、[实验与系统](docs/tools-experiments.md)、[实验图与可编辑插图](docs/tools-figures.md)、[写作、编译与评审](docs/tools-writing.md)。

如果你已在多个会话里做过同一项工作，可以先[合并决定和证据](docs/07-handoff.md)。要沿用较早的稿件或插图时，先[对照三份材料](docs/revision-decisions.md)，以免把后来订正的数字也改回去。

## 多判对一件，论文里可以怎么写？

在 12 件合成零件上，规则甲判对 8 件，规则乙判对 9 件。单看准确率，乙高出 8.33 个百分点。对齐每个零件的编号后，还能看到另一件事。

![合成案例。由甲改为乙，3 件从错转对，2 件从对转错。](examples/report/figure.svg)

乙纠正了 3 个错误，也引入了 2 个新错误。怎样用一张表、一幅图和一段话讲清楚这件事？如果评审追问“能否证明第二个传感器有用”，该改文字还是补实验？[演练](examples/README.md)把原始读数、两份预测、配对复算、结果段和三条评语放在一起，读者可以逐件查证。

## 运行轻量示例

使用 Python 3.10 或更高版本。核心工具只用标准库，无需 GPU、模型账号或真实研究资料。在仓库根目录执行。若 Windows 终端中文显示异常，在 UTF-8 终端中将下文的 `python` 换成 `python -X utf8`。

~~~shell
python tools/workflow.py demo local/demo
python tools/workflow.py verify local/demo
~~~

打开 `local/demo/report.md`，核对图、表与[逐件记录](examples/report/paired.csv)。第二条 Python 命令会重新计分，重建图表与报告并核对 SHA-256 清单。重复演练时用新目录，已有目录不会被覆盖。

## 按进度选择工作表和提示词

直接下载[工作表](templates/)，或使用[已建立的工作区](#建立自己的课题工作区)。根据当前任务选一行开始。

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

本项目公开研究方法、教学材料和两项独立的人工智能研究示范。个人论文、私有数据、原始语料和图像数据集、模型权重、参考原文及学校模板均不随仓库发布。合成演练数值仅作讲解。实测结果的适用范围见[计算机视觉](vision/README.md)与[自然语言处理](study/README.md)实验说明。涉及学校格式、匿名、成果复用和 AI 使用时，按本人适用的正式要求处理。本仓库代码与文档统一采用 [MIT 许可](LICENSE)。外链项目、技能、软件和服务各有自己的许可或使用条款。

欢迎通过 Issue 或 Pull Request 带来其他学科的工作方法、反例和可复算工具。请先看[贡献说明](CONTRIBUTING.md)，只提交有权公开的最小示例。

---

[![本地优先](https://img.shields.io/badge/privacy-local--first-007f72?style=flat-square)](#使用边界与贡献) [![Python + XeLaTeX](https://img.shields.io/badge/stack-Python%203.10%2B%20%7C%20XeLaTeX-3265bc?style=flat-square)](#建立自己的课题工作区) [![Release v1.0.0](https://img.shields.io/badge/release-v1.0.0-2b7a4b?style=flat-square)](https://github.com/wind127/thesis-workflow/releases/tag/v1.0.0) [![MIT](https://img.shields.io/badge/license-MIT-536579?style=flat-square)](LICENSE) [![Windows 和 Linux 自动检查](https://github.com/wind127/thesis-workflow/actions/workflows/vision-v1.yml/badge.svg?branch=main)](https://github.com/wind127/thesis-workflow/actions/workflows/vision-v1.yml)
