# 让 Codex 使用学位论文工作流

这个可选 [Skill](../skills/thesis-workflow/SKILL.md) 帮助 Codex 判断下一步该核实哪些证据、运行哪个脚本、怎样从研究结果回查正文。它包含任务说明与界面元数据。数据、Python 环境、排版工具和研究脚本仍由项目提供。只想运行命令行工具的读者可以直接看[接入指南](project.md)。

## 按一份已有底稿试改一节

> 阅读 docs/04-writing.md 与 docs/draft-to-section.md。以 templates/section.md 记录上一段留下的问题、原稿可保留的句子与需要补的证据。从合成零件案例中选一个结果段，先查表前的比较条件，再复算表后的差异。给出保留原来论述顺序的最小修订，连同涉及的图表、摘要和小结定位一起交付。先在副本试改。

把这项任务用于自己的材料时，指定目录、文字底稿和证据各自的版本与读取范围。保密材料只在获准环境中使用。

## 无需安装即可试用

把仓库克隆到本地，在仓库根目录打开 Codex，发送以下任务。

> 阅读 skills/thesis-workflow/SKILL.md，按其中的核验要求，对照已发布的实验记录检查首页文本分类表和论文结论的四个均值。只读已有文件，说明核验了什么、还有什么不能下结论。

对应的可复核命令如下。以下示例均从仓库根目录运行，使用 Python 3.10 或更高版本。

~~~shell
python -X utf8 tools/claims.py evaluation/claims.json --root .
~~~

预期核对 400 行实验记录、4 个指标、2 处上下文和 8 个数字。这里只验证指定的均值与文本对应关系。样本身份、上游训练及摘要中的其他数字还需要各自的证据。[了解核验约定](claims.md)

## 可选安装

希望在本仓库中使用 `$thesis-workflow` 时，可将技能目录复制到本仓库的 `.agents/skills/`。以下命令适用于 Windows、macOS 和 Linux 的常见终端。已有同名目录时会停止，不覆盖原文件。

~~~shell
python -c "import shutil; shutil.copytree('skills/thesis-workflow', '.agents/skills/thesis-workflow')"
~~~

这会新增项目本地文件，不需要提交这些副本。若希望跨仓库使用，可将目标目录改为个人主目录下的 `.agents/skills/thesis-workflow`。只复制一处，避免同名技能重复出现。复制后可在新会话中通过 `$` 查找，必要时重启 Codex。参考 [Codex 技能目录及发现机制](https://learn.chatgpt.com/docs/build-skills)。在另一个项目调用时，告诉 Codex 工具库的实际路径，避免误把其他项目的同名脚本当成本仓库入口。升级时先比较本地副本与仓库中的版本。

## 先跑一个有解析解的小研究

> 用 $thesis-workflow 阅读 examples/mini-study 的配置与三个阶段脚本，复算合成功率曲线的能耗。解释为什么采样区间数从 12 翻倍到 24 后，中点法的绝对误差反而略大。保留原始结果，再续跑核对一次。

~~~shell
python -X utf8 tools/project.py examples/mini-study/project.json local/skill-power
python -X utf8 tools/project.py examples/mini-study/project.json local/skill-power --resume
~~~

第一条命令要求新目录。查看 `local/skill-power/report.md`，解析积分为 104 Wh。两次中点法偏差分别为 +29.993056 和 −30.001736 Wh。两个网格都反复采到相同相位，改变网格又使取样的相位发生变化。第二条命令核对已完成阶段，跳过积分与写作，重新检查 8 个积分值和对应偏差。这个算例使用合成信号，无需下载数据或训练模型。

另一个轻量入口适合练习配对比较和报告复算。它使用[合成零件数据](../examples/parts.csv)。

~~~shell
python -X utf8 tools/workflow.py demo local/skill-pairs
python -X utf8 tools/workflow.py verify local/skill-pairs
~~~

## 从新课题开始

> 用 $thesis-workflow 开展“输入分辨率对图像分类准确率和延迟的影响”研究。先核对公开数据、许可和计算预算，写出可能推翻预期的观察。固定测试图像与硬件条件，明确是否重训、计时是否包括预处理、预热次数及延迟汇总口径。先跑一个小规模条件确认可执行，再按记录好的预案完成可行的比较。保留失败结果，写清未验证范围，不对外发布。

1. 新课题可先运行 `python -X utf8 tools/workflow.py init local/my-study`。在生成的工作表中记录目标、数据和评价规则，保留实验前版本。原始图像进入本地私有目录，先核对哪些内容可以公开。
2. 根据[通用配置](project.md)为新问题编写测量、汇总及独立核验脚本，配置放在 `local/my-study/project.json`。初始化同时提供写作约定、工作表和复核清单。项目脚本会以当前用户的权限运行，执行前请审阅代码。
3. 配置与输入齐备后，运行 `python -X utf8 tools/project.py local/my-study/project.json local/run-01`。将运行记录对应到图表和正文。对值域、分母、数据划分或输出有疑问时，从原始产物重算。论文本身还需由作者逐项核实。

查阅[视觉研究配置](../vision/project.json)可以了解包含缓存、训练和排版的项目如何组织。直接复跑它会执行已经写好的视觉研究。要更换题目，需要重新制定研究问题、数据流程、脚本、正文与核验规则。

## 让另一位评阅者独立核验

把以下任务交给没有参与写作的评阅者，附上预案、原始记录、数据说明、脚本、成稿及允许访问的路径。

> 用 $thesis-workflow 对指定版本做只读审阅。从摘要选择一个足以改变结论的主张，追到表格和原始记录，用不同于原程序的算法复算。核对输入重合、调参数据、分母、单位、误差条、引用原文和实际排印页。给出能否支持该主张的判断、证据位置、一个可能改变判断的反例和仍缺的证据。保存初次意见，修订后的复查另记。明确这是 AI 审阅还是人类审阅。

若评测对象是核验工具，另请评测者只按照对外接口构造正常和错误样本，使用副本并提前保存测试集摘要。开发者冻结被测版本后再揭示样本。首轮漏报、误报、异常退出及揭示后的回归结果分开呈现。工具发现已知错误的能力不能转换成新论文的通过率。
