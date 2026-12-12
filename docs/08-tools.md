# 08　做一篇实验型学位论文，各阶段用了什么

有一次，编辑器里已经能看到新题名，正式 PDF 的封面却还是旧的。只说“用 LaTeX 写论文”帮不上忙。得知道**在哪个编辑器保存、哪份源稿参加编译、拿哪一页验收**。这里按这种方式整理每个阶段的工具。

## 按眼前的任务查工具

表中的链接通往实际用法、项目出处和示例。选一行就能开始。做完后，把最后一列的材料交给下一步。

| 阶段 | 用过什么，为什么用 | 具体操作 | 应留下什么 |
| --- | --- | --- | --- |
| 定方向、搭目录 | 用 ChatGPT 讨论不同分章办法，用 Codex、`prompt-master` 和 `academic-research-suite` 约束讨论范围 | [把作者已定标题与可选项分开](tools-skills.md)，用 [python-docx 对读 PDF 书签](tools-writing.md#1确认目录检查正文有没有跟着变) | 确认过的目录、每节的研究问题和变更理由 |
| 找证据、核引文 | 用 `citation-management`、Crossref 校题录，用 ripgrep、PyMuPDF 回到引文和原页 | [用一条 DOI 演练两次核对](tools-writing.md#2核对题录再核对引文) | 每条论述对应的来源、页码与支持范围 |
| 设计对照、筛候选 | 用 ARIS 等六个项目检查替代解释、比较单位和训练预算 | [逐项看参考了什么](tools-experiments.md#设计实验时先找一个能推翻解释的对照)，再写[一轮短训记录](../templates/experiment.md) | 一个可能推翻主张的比较、固定成员和取舍规则 |
| 跑实验、提速、续跑 | 用 Python、NumPy、scikit-learn、Numba、PyTorch 跑本地任务，长任务用 Colab | [检查基线适配，计时并判断是否转到云端](tools-experiments.md#跑基线时分清公开实现和本地适配) | 版本、划分、种子、预测、计时与失败项 |
| 复算、验证系统 | 用 scikit-learn 对齐预测，用 SQLite 查逐件日志 | [从同一份 CSV 计算 Macro-F1，再汇总日志](tools-experiments.md#从预测到系统独立核对两次) | 成员差异、指标分母、实测范围 |
| 画实验图和表 | 用 Matplotlib、booktabs 和三项[制图技能](tools-skills.md#3结果图方法图和可编辑图册)让图表共享数据 | [从 12 行记录画图并输出三线表内容](tools-figures.md#1从预测生成实验图和三线表) | 数据快照、作图脚本、图表和口径说明 |
| 画方法图、改可编辑图册 | 用 TikZ、draw.io、FigureForge、PptxGenJS 和 Tabler Icons 表达处理顺序、保留可编辑对象 | [编译单图](tools-figures.md#2从规则画出方法图) · [检索同类构图、试改 PPTX](tools-figures.md#3找构图参考再交可编辑-pptx) | 可编辑源、单图导出、逐图对应关系和整页校样 |
| 分节起草、最小修改 | 用本地写作逻辑 V2.0 和 `research-writing-skill` 组织论证，用两套段落索引分开找范例和原句 | [按作用查段，再按编号读上下文](tools-writing.md#3用参考论文规划一节再回到底稿改原段) | 本节要回答的问题、证据位置、改前改后文字 |
| 排版、核样 | 用 BiWrite 预览，基于 njusttt，使用 latexmk、XeLaTeX 和 Biber 正式编译 | [分开预览与正式目录](tools-writing.md#4在-biwrite-看预览从保存的主稿编译) · [从 PDF 查字体和图框](tools-figures.md#4从成稿反查字体图框与页码) | 同版源稿、PDF、源码定位文件及编译日志 |
| 评审、优化、复审 | 用 `academic-paper-review` 组织审读，借助 thesis-review-logic 核查受审材料，再用 PyMuPDF、pypdf 检查原页批注 | [跑一次合成论文终审](tools-writing.md#5冻结受审稿逐项核对证据) · [复核批注](tools-writing.md#6把意见贴回原页验收批注和修订稿) | 问题原号、证据、作者决定、修改位置、复审结论 |

## 不同会话怎样分工

以下是这篇论文实际出现过的分工。同一种工作也能在其他环境完成。能否读到本次附件、能否回写正式工程，要在交接时另外确认。

| 工作环境 | 为什么在这里做 | 可复用的请求 |
| --- | --- | --- |
| [ChatGPT 普通聊天与项目](https://help.openai.com/en/articles/10169521-projects-in-chatgpt) | 讨论写作逻辑、试标段落、迭代插图方案。容易快速比较几种解释 | “按每段回答的问题给这三段分类。写下分歧最大的两处和依据。先别改原文。” |
| [ChatGPT](https://chatgpt.com/) 中的 Work 会话 | 用当轮提供的文档或图册做整批核对，形成逐项意见、候选修订和交付说明 | “先列出能打开的附件及版次。逐页列出图号、需修改的元素、应保留的内容和校验方法。缺失附件单列。” |
| [Codex](https://github.com/openai/codex) 与本地项目 | 能从代码和真实输出核对说法，实际修改受版本管理的文件并运行检查 | “从摘要找到这项数值，定位生成它的脚本和预测。先独立复算，列出差异和会受影响的段落。本轮只读。” |

维护一份 [AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md) 说明正式入口、数据限制、编译方式与验收条件。实验约定变化时一起更新。下面是把当时的做法缩成一份可改的示例，放入自己的私有工程，替换其中路径和命令。

~~~markdown
# 本轮约定
- 目录以确认的 outline.docx 为准。正文只改 main.tex 引入的章节。
- 原始数据只读。逐条预测放在 runs/<运行号>/，先按 ID 核对成员再比较。
- 探索结果和正式结果分开。看过测试表现后改方案要登记。
- 正式编译执行项目的 build.ps1，预览另存。复查结果页和引用它的摘要。
- 大改前后各留一份完整 PDF，记录各自的源稿提交与未解决的问题。
~~~

网页和桌面端交替使用时，传一张[交接单](../templates/handoff.md)，只放完成下一步所需的信息。候选附件后来是否入稿，回到正式入口查。遇到同一张图有多版，按[选版步骤](revision-decisions.md)保留后来查实的勘误。

## 给一次修改留下可复查的版本

原项目用 [Git](https://git-scm.com/docs/git-diff) 记录源稿、脚本和配置的差异，用 [PowerShell 的 Get-FileHash](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/get-filehash) 比较文件内容。提交号定位受版本管理的源码，文件摘要用来确认手头副本是否相同。在用 Git 克隆的本仓库根目录，可以先练习只读核查。

~~~powershell
git rev-parse HEAD
git status --short
git diff HEAD -- examples/report/paired.csv
Get-FileHash -Algorithm SHA256 -LiteralPath examples/report/paired.csv
python tools/workflow.py verify examples/report
~~~

如果当前表和已提交版本相同，第三条没有输出。最后一条另外复算结果。收到另一份同名表时，也计算它的 SHA-256，摘要有差异就比对成员、顺序、数值和换行。要一次记录多份材料，可试[清单工具](snapshot.md)。

## 怎样读这些记录

- **实际运行或操作**有脚本、生成物、检查或交付记录。例如终审命令和原页批注各有独立操作。仅从某轮交付说明能确认的用法会注明范围。
- **参考方法**有具体取舍。例如借鉴某个项目组织对照的步骤，实际训练仍用自己的代码。只出现在推荐列表、机器上已安装或下载过的项目不据此计入。
- **仓库练习**使用合成数据或假设文件，程序和提示词为公开复用而改写。文中的 `tools/` 是本仓库整理的配套程序。原来的完整工程、对话和附件不随库公开。
- 本仓库代码和文档采用 [MIT](../LICENSE)。工具页还涉及商业软件、在线服务和单独授权的技能。链接指向各自的项目或说明，使用时查看对应条款。固定提交方便复查当时读过的内容，其余链接可能随上游更新。

[从技能名称查调用示例](tools-skills.md) · [实验及系统](tools-experiments.md) · [图表制作](tools-figures.md) · [写作与评审](tools-writing.md) · [返回首页](../README.md)
