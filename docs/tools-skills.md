# 论文里实际用过的技能，怎样给出任务和验收条件

[按阶段查全部工具](08-tools.md) · [完整任务提示词](../prompts/) · [跨会话交接](07-handoff.md)

这里依据论文任务中读过的技能说明、执行记录和对应交付整理。部分技能提供检查思路，部分带有可执行脚本。读过一份说明，不代表跑过其中列出的每条命令。下表最后一列是为复用新写的例子，均可替换为自己的材料。

**先试一条。** 在支持[显式调用技能](https://learn.chatgpt.com/docs/build-skills)的 Codex 环境中，确认当前已加载技能名称，再输入下面这段。没有对应技能，也可以把后面的任务交给熟悉统计的同学。美元符号开头的是对话指令，不要粘到终端。

~~~text
$experimental-design
请只读 examples/report/paired.csv。A 和 B 都对同一批零件作出判定。
先查配对单位、重复编号和缺失值，再列出两种相反方向的变化。
请回答，能否把乙的优势单独归因于第二项读数？还要补哪一种对照？
不要修改 CSV，也不要另造实验结果。
~~~

合格的回答应指出，12 件有 12 对预测，不能按 24 件算。3 件从错转对，2 件从对转错。乙还改变了判定规则与阈值。只比较这两列，无法把净增的一件归因于某个单独因素。详见[可复算的答案](../examples/README.md)。

## 1　定目录，核文献

| 技能与出处 | 在论文里怎样用，为什么要用 | 可以接在技能名后的请求 |
| --- | --- | --- |
| [prompt-master](https://github.com/nidhinjs/prompt-master/blob/main/SKILL.md) | 反复修改目录设计和评议提示，把作者定下来的章名、可商量的层级、评价依据分开，避免下一轮又重排已定内容 | “把我的目录评审要求整理成一份指令。保留指定章名，只比较二级标题，要求每条建议给出受影响的研究问题。” |
| [academic-research-suite · ARS-Codex](https://github.com/Imbad0202/academic-research-skills-codex/blob/v3.24.2/plugins/ars-codex/skills/academic-research-suite/SKILL.md) | 规划时查论文结构工作流与章节职责，运行 PDF 预检，确定哪些原页可读、哪些材料还需补齐 | “先核对提纲和已有成果能否读取。把每章的输入、要回答的问题和下一章会用到的输出列成表。缺材料处留空。” |
| [citation-management](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/citation-management/SKILL.md) | 核对出版信息、统计参考文献的年份和语种，再回查引用处。参考分布用于查漏 | “将题录键、原刊信息、DOI 与引用句逐项配对。只有摘要时，标出无法核对的细节。查不到就列待查。” |

执行完要能拿到[计划与目录取舍](../templates/plan.md)和[逐句引文记录](../templates/literature.md)。确认期刊与 DOI 对应，仍不能证明这篇文献支持某项具体结论。

## 2　设计实验，决定哪些值得再跑

有些技能直接从固定版本的仓库阅读，未作为独立命令安装。可把链接里的检查问题用于本地实验方案，按下表逐项记录。

| 技能与出处 | 当时的用途 | 请求示例 |
| --- | --- | --- |
| [experiment-plan · ARIS](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep/blob/ae2e4ae49d12ed8cce01f4927c43c7ade97271df/skills/experiment-plan/SKILL.md) | 为方法主张补能推翻它的比较 | “写出支持和削弱‘必须配对’的两种可能结果。只改配对关系，列出需要固定的条件。” |
| [idea-evaluator · Supervisor-Skills](https://github.com/HKUSTDial/Supervisor-Skills/blob/364d96236dab51eacbeb45bcfb56ebd7e3938d5c/skills/idea-evaluator/SKILL.md) | 找更简单的替代解释，决定哪个对照优先 | “增加第二个输入还改变了哪些条件？如果只能补一组实验，哪组最能排除容量增加的解释？” |
| [experimental-design · Scientific Agent Skills](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/experimental-design/SKILL.md) | 审查计分单位、配对和不同数据的用途 | “标出哪批数据用于拟合、早停、选方案和最终计分。复用查询集时说明每轮变化来自哪里。” |
| [ml-training-recipes · Orchestra](https://github.com/Orchestra-Research/AI-Research-SKILLs/blob/773a52944ba4747a18bd4ae9ade53fff041adcbc/10-optimization/ml-training-recipes/SKILL.md) | 对照实现与实验表，核查训练配方是否公平 | “逐项比较初始化、掩码、参数量、调参次数和训练预算。列出仍不能归因于单个模块的差异。” |
| [autoresearch · Orchestra](https://github.com/Orchestra-Research/AI-Research-SKILLs/blob/773a52944ba4747a18bd4ae9ade53fff041adcbc/0-autoresearch-skill/SKILL.md) | 先做小范围探索，再把观察结果带回研究问题，取舍下一轮实验 | “每轮只改一项，给定预算和停止条件。保留失败尝试。只用验证结果选下一轮。” |

最后一行是技能名。另一个同名的 [karpathy/autoresearch](https://github.com/karpathy/autoresearch/blob/228791fb499afffb54b46200aca536f79142f117/program.md) 是单独读过的研究项目，参考了固定预算和记录尝试的方式。实际代码、基线与计时方法见[实验工具](tools-experiments.md)。

## 3　结果图、方法图和可编辑图册

| 技能与出处 | 当时怎样用 | 请求示例 |
| --- | --- | --- |
| [academic-plotting](https://github.com/Orchestra-Research/AI-Research-SKILLs/blob/773a52944ba4747a18bd4ae9ade53fff041adcbc/20-ml-paper-writing/academic-plotting/SKILL.md) | 判断该画比较图还是流程图，核查分组、单位、原始数值和入稿版面 | “请用逐件记录画两条横条，分别展示错转对、对转错。给出每条对应的 ID 和生成脚本。” |
| [nature-figure](https://github.com/Yuan1z0825/nature-skills/tree/3f036d8db022eadd1efb3058a432d69a3f3debad/skills/nature-figure) | 布局、标注和导出检查，结合论文里的实际图宽复读 | “按最终印宽检查最小字、图例遮挡和边缘裁切。列出须回源修改的地方，保持数据不变。” |
| [paper-figure · ARIS 的 Codex 版](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep/tree/ae2e4ae49d12ed8cce01f4927c43c7ade97271df/skills/skills-codex/paper-figure) | 编排 LaTeX 三线表，图和表从同一份结果取值 | “从两列预测输出方法、正确件数、总件数。对照图中净变化，说明表中差一件而图中出现五件的原因。” |
| [scientific-schematics](https://github.com/K-Dense-AI/scientific-agent-skills/blob/main/skills/scientific-schematics/SKILL.md) | 一轮图册重绘参考了规划与审图思路，原生图形另做 | “把方法段转成节点、输入、输出、连接依据四列。逐条查箭头，特别找出误入预测环节的标签。” |
| [pptx 的公开同名版本](https://github.com/anthropics/skills/blob/main/skills/pptx/SKILL.md) | 处理已有演示文稿中的中文标签，核对页序、图号和对象可编辑性 | “保留几何对象与连接关系，先改一页中文标签，导出后标出字体替换、遮挡和溢出。不要将整页合并成图片。” |

不同版图册的制作路径有差别。见[从 CSV、TeX、SVG 到 PPTX](tools-figures.md)，其中有可以独立运行的绘图与编辑练习。

## 4　写正文、审稿和返修

| 技能与出处 | 当时怎样用 | 请求示例 |
| --- | --- | --- |
| [research-writing-skill](https://github.com/lth0/codexSkill/blob/main/skills/codex/research-writing-skill/SKILL.md) | 调整绪论论证顺序、检查技术章节的承接和重复段首。用选定底稿保留原意 | “连读这三段。只改第二段接不上前文的地方，保留公式、数值和引文。逐句说明改动解决了什么。” |
| [academic-paper-review](https://github.com/bytedance/deer-flow/blob/main/skills/public/academic-paper-review/SKILL.md) | 早期比较参考论文和目录，后期对照评语、正文与图表做复审 | “把‘乙在所有条件下都更好’拆成可查的判断。找出乙发生退步的样本，指出哪些措辞超出证据。” |
| [thesis-review · thesis-review-logic](https://github.com/wind127/thesis-review-logic/blob/4787e10bbf45af54e2ad18d1d147b2db0ad46f0c/skills/thesis-review/SKILL.md) | 固定全稿版本后组织多项审查。把论文内部对读、查原始记录、材料不足分开，再安排复核 | “从摘要追到结果表、代码和逐件预测。保留每个问题的原号、页码、核实范围和最小修改建议。本轮不改原稿。” |

`research-writing-skill` 和 `academic-paper-review` 链接中的说明与本地所用文本一致。前者在[另一公开仓库](https://github.com/ai-tools-mtl/academic-skills/blob/main/research-writing-skill/SKILL.md)也有相同内容，无法凭此判断最初从哪一份安装。写作时另用本地写作逻辑 V2.0，公开版保留了[31 项写作核对要点](writing-checklist.md)。终审工具的[命令、示例和验收](tools-writing.md)可单独练习。

## 5　文件处理和交付前的辅助技能

这些步骤跨多个阶段。客户端配套技能采用当时环境提供的版本。找不到可核实的相同发行包时，下表给出功能文档、公开同类版本或本仓库中的等效操作。

| 用过的技能 | 解决的问题和实际操作 | 复用示例 |
| --- | --- | --- |
| `documents` · [DOCX 处理方法](tools-writing.md) | 读取提纲、实验方案和审阅内容，整理可编辑交流稿，核对正文与表格 | “逐项对照 DOCX 与 Markdown 的标题、表格数字和批注。标出导出后跨页断开的表头。” |
| `pdf` · [公开参考版](https://github.com/openai/skills/blob/main/skills/.curated/pdf/SKILL.md) · [原页核验](pdf-audit.md) | 从论文原页核实段落和公式，检查编译后的图框与分页。遇到断行和符号疑点回到渲染页 | “分别提供文件页和纸面页。对照原页确认下标、图例是否完整。不要只看提取文字。” |
| `computer-use` · [客户端功能说明](https://learn.chatgpt.com/docs/features) | 确认编辑器里实际显示的预览、所选文档与保存状态，排查正式稿没更新的原因 | “只检查当前窗口。记录所选章节、预览类型和可见题名，再与正式 PDF 对照。不要替换正式稿。” |
| [skill-installer](https://github.com/openai/skills/blob/main/skills/.system/skill-installer/SKILL.md) | 按仓库、提交和子目录安装选定的绘图技能，核对同名目录和共享资源 | “先列出 nature-figure 对应提交与配套目录，检查本地有无同名版本。完成安装后逐文件对照上游。” |
| [writing-plans](https://github.com/obra/superpowers/blob/main/skills/writing-plans/SKILL.md) 与 [verification-before-completion](https://github.com/obra/superpowers/blob/main/skills/verification-before-completion/SKILL.md) | 在实现和检查阶段读过计划与交付核验说明。可把每项修改拆成能独立检查的步骤 | “先列步骤和各步产物。交付前重跑本次相关检查，给出命令、结果和未验证项。预览与正式编译分别记录。” |

**筛选时做过的取舍。** 在早期段落试标中，MinerU、Docling、LangExtract 出现在候选方案中，该轮实际处理使用了 Python、PyMuPDF 与 JSON Schema。另有一轮安装和比较了 `paper-write`、`codegen-doc`、`drawio-diagram`，仅凭那次记录无法确认它们参与了正式稿。上面的技能不需要一次装齐。

[回到阶段总表](08-tools.md) · [查实验](tools-experiments.md) · [查插图](tools-figures.md) · [查写作和评审](tools-writing.md)
