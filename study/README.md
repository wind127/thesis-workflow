# 少样本文本分类中预训练语言模型的表示适配与置信度校准研究

**[下载 85 页 PDF](https://raw.githubusercontent.com/wind127/thesis-workflow/main/study/showcase/thesis.pdf) · [下载 LaTeX 源码包](https://raw.githubusercontent.com/wind127/thesis-workflow/main/study/showcase/latex-source.zip) · [浏览各章](manuscript/) · [400 组指标](showcase/metrics.csv) · [查看审稿前后](showcase/review.md) · [复算记录](showcase/run.json) · [从头研究的任务书](goal.md)**

一个用户说“支付被拒”，另一个说“转账被拒”。每种意图只标注四条例句，应该用几条句向量的平均方向代表该类，还是让模型联合学习所有类别的边界？知道哪种方法判得更准，能推断它的置信度也更可靠吗？

[![示范论文第 1、50、63 页，分别展示封面、学习曲线和可靠性曲线](showcase/preview.png)](showcase/thesis.pdf)

只想改稿或查看排版，可以下载 [LaTeX 源码包](showcase/latex-source.zip)。解压后在文件夹中用 XeLaTeX 编译 main.tex 三遍即可。包内已附实测数据生成的摘要、表格和矢量图，离线排印无需 Python 或模型。

## 怎样阅读这次实验

| 想查的问题 | PDF 文件页码 | 对应证据 |
| --- | --- | --- |
| 怎样约定问题和理论条件 | 7–24 | [选题与研究问题](manuscript/intro.tex) · [理论](manuscript/theory.tex) · [43 条书目](manuscript/refs.tex) |
| 标注怎样划分，测试文本有无重复 | 25–34 | [语料与抽样](corpus.py) · [统计程序](profile_data.py) · [实际统计](showcase/profile.json) |
| 分类和校准怎样实现 | 35–46 | [四种读出](learn.py) · [温度拟合与评价](calibration.py) |
| 换一种方法，错在哪些请求上 | 47–57 | [分类统计与作图](findings.py) · [分类结果](showcase/scores.json) · [配对计数](showcase/paired.json) |
| 如何辨认高置信错误 | 58–71 | [概率结果](showcase/calibration.json) · [第六章](manuscript/calibration.tex) |
| 结论适用于哪些任务 | 72–74 | [讨论与限制](manuscript/discussion.tex) |
| 为什么只增加岭惩罚不能得到单位原型 | 79–82 | [推导及探索性对照](manuscript/sensitivity.tex) · [对照记录](showcase/extension.json) |
| 怎么从预测检查正文的一行数字 | 83–85 | [附录 B 的完整算例](manuscript/records.tex) |

首次研究由 AI 助手依据研究目标完成选题、查证、编程、实跑、起草、相互复核和修订。仓库保留了本次写成的章节、参考文献与可执行的研究步骤。复现命令会重新计算数据、图表、双语摘要和主结果段，结合已有章节编译。它不会调用付费写作模型，也不能给任意题目自动生成已经通过学术评审的论文。

## 从空目录复算

在已安装 Git、Python 3.12 和完整 TeX Live 的机器上运行。需能从终端调用 xelatex，含 ctex、Fandol、TikZ、siunitx 及常见数学排版宏包。实测环境为 Windows、Python 3.12.11、TeX Live 2022。下面使用单独的虚拟环境。

~~~shell
git clone https://github.com/wind127/thesis-workflow.git
cd thesis-workflow
python -m venv .venv
~~~

Windows PowerShell 运行 `.\.venv\Scripts\Activate.ps1`，macOS 或 Linux 运行 `source .venv/bin/activate`。激活后执行以下命令。

~~~shell
python -m pip install -r study/requirements.txt
python -X utf8 tools/workflow.py thesis local/paper
~~~

完成后打开 **local/paper/main.pdf**。输出目录必须是新的。全程采用 CPU，不需要训练大模型。首次运行从原发布方取得约 94 MB 文件，按 [assets.json](assets.json) 中的 SHA-256 检查。输入和按文本顺序计算的向量保存在 local/nlp。需要完全重算编码时，指定新的缓存目录。

~~~shell
python -X utf8 tools/workflow.py thesis local/second --cache local/fresh-inputs
python -X utf8 -m unittest discover -s tests -v
~~~

网络受限时，可按清单中的文件名和哈希提前准备五个文件，使用 `--cache` 指向它们的父目录。缓存摘要不符、预测漂移、温度改变准确率、引用未解析或图表越界等问题会中止交付。可在输出目录里查看已完成的步骤，核对版本及 main.log，处理原因后换新目录重试。不要通过覆盖 [reference.json](reference.json) 绕开核验。

### 修改文字与核对版本

主文件是 [main.tex](manuscript/main.tex)。图表、摘要和量化段落由运行入口放入 gen/，所以仅下载单个主文件无法编译。生成目录内的源文件可以独立编辑和编译。建议先保留初次运行目录的原件，用副本改稿。以下为不修改内容的版本核查与预览。

~~~shell
cd local/paper
python -X utf8 ../../tools/snapshot.py check manifest.json
python -X utf8 ../../tools/pdf_audit.py main.pdf
python -X utf8 ../../tools/study_preview.py main.pdf preview.png
~~~

如需重新排印，在副本内运行 `xelatex -no-shell-escape -halt-on-error main.tex` 至交叉引用稳定。要让修改进入以后的复算，编辑仓库里的 manuscript/，动态部分改 [compose.py](compose.py)，再用新目录重跑。PDF 创建时间和排版系统会影响文件哈希与分页，比较不同运行时应优先核对成员、预测与指标。输出中包含逐条预测，不应自动推送到公开仓库。

## 实验和复核经过

1. **在测试前确定问题。** [协议提交 44a6ad3](https://github.com/wind127/thesis-workflow/commit/44a6ad306a7e25d6d82ac4224f46febce942435c) 固定语料与模型摘要、每类 1、2、4、8、16 条支持样本、十个种子和每类四例下 R 减 P 的主比较。抽样轮次共享同一个官方测试集。
2. **准备语料和表示。** [CLINC150](https://github.com/clinc/oos-eval) 使用范围内的意图，[BANKING77](https://github.com/PolyAI-LDN/task-specific-datasets/tree/master/banking_data) 使用全部 77 类。用 [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) 的冻结 ONNX 模型做掩码平均池化与归一化。编码 35,583 条记录，包含留出的验证材料。所有表示逐句计算。
3. **同一份例句比较四种方法。** W 是词项哈希原型，P 是单位句向量原型，C 先按支持集中心平移，R 是无截距岭回归。十轮均值下 P 与 R 的四例准确率分别为 84.45% 与 81.20%、74.16% 与 71.48%。校准另用每类 10 条标注，拟合一个正逆温度。原始 softmax 的单位刻度是分析参照，不能当作模型提供的原生概率。
4. **检查平均值遗漏的信息。** [逐行比较工具](../tools/paired.py) 以“种子-记录号”配对 75,800 次预测，与矩阵计算交叉核对。两个测试集实际共 7,580 条记录。按类求和、权向量单位化、正则扫描与排除重复是看到主结果后的分析，未据此更改主参数。
5. **审阅并修订。** [初稿和修订](showcase/review.md) 保留了程序怎样把只给均值的段落改成可复核的主比较。首次研究另有独立 AI 复算，发现有必要把“误判减少”分成纠正和转向别的错误类别。还限定了强正则化结论指预测类别，权重本身趋于零。43 条来源经书目信息核验，未将其表述为逐篇通读或人类同行评审。
6. **排印并验收。** [当前运行记录](showcase/run.json) 给出各步用时、源码和输入摘要。修订版复用了经过校验的句向量，重新拟合并执行[两项补充对照](showcase/sensitivity.json)，从方案准备到成稿审查约 183 秒。XeLaTeX 编译三遍，85 页共 12 幅图、29 张表、54 个书签。核对全部 256 个内部链接的目标页范围、书签、空白和未解析引用。字号筛查提示 44 页含小于 8 pt 的片段，主要涉及公式上下标、近 8 pt 的字和对数轴指数。已查看页面缩略图及重点页，打印前请按目标纸张复核。

### 修订版的自动评测

生成过程中先独立重算分类结果、核对关键表格与正文，再从编译后的 PDF 提取数字和学习曲线坐标。失败会中止交付，具体信号见运行目录中的 validation.json。公开示范稿附有[59 项检查](showcase/validation.json)，空字符串表示该项未发现差异。[评测说明](../evaluation/README.md)列出原版漏检、修订和反例，另有[定性审阅](../evaluation/peer-review.md)可查验仍需新数据的问题。

~~~shell
python -X utf8 tools/evaluate.py release
python -X utf8 tools/evaluate.py run local/paper
python -X utf8 tools/evaluate.py benchmark local/paper
~~~

第一条直接检查仓库交付物。后两条使用修订版入口生成的完整运行目录。成稿的部分判断按本案例的句子、模板和图形规则编写，重新措辞时请同步调整规则并复核。其他论文可先采用[通用正文核数工具](../docs/claims.md)。

## 匿名复现实测

下表记录首次发布时的复现结果。原版从 [fc00c57](https://github.com/wind127/thesis-workflow/commit/fc00c57e62464d1d9f1db1313766839cf2e22c6f) 匿名克隆，在同一台机器的全新 Python 3.12 环境中安装依赖，使用空缓存执行复算命令。对照[原版记录](https://github.com/wind127/thesis-workflow/blob/fc00c57e62464d1d9f1db1313766839cf2e22c6f/study/showcase/run.json)与[原版空缓存运行记录](showcase/clean-run.json)，后者从准备方案到完成审查耗时 218.5 秒，含下载，不含环境安装。耗时随设备和网络变化。

| 验收项 | 两次独立运行的对照结果 |
| --- | --- |
| 每个支持集与每条测试记录 | 成员、顺序、参考标签一致 |
| 两组预测数组 | 900,000 和 616,000 次分类输出逐个一致 |
| 分类与概率指标 | metrics.csv 及包含完整精度结果的 metrics.json 逐字节一致 |
| 附加分析 | 逐条配对、语料统计、敏感性分析与校准汇总各文件逐字节一致 |
| PDF | 均为 85 页，每页提取文字及书签一致。编译时间等元数据不同，文件摘要不同 |
| 离线 LaTeX 包 | 独立解压，三次 XeLaTeX 编译，逐页文字和书签与展示版一致 |
| 自动测试 | 48 项中通过 47 项。当前 Windows 环境无法创建符号链接，跳过 1 项 |

两次记录中的 assets.json 文件换行不同，解析内容与五项输入摘要相同。以上属于同机重现，未验证所有硬件或 TeX 版本。复算后，在仓库根目录执行以下标准库检查即可对照指定的成员、预测摘要和公开指标。

~~~python
from pathlib import Path
import json

run = Path("local/paper")
study = Path("study")
reference = json.loads((study / "reference.json").read_text("utf8"))
observed = json.loads((run / "evidence.json").read_text("utf8"))
assert observed == reference
for name in ("metrics.csv", "paired.json", "scores.json", "extension.json",
             "profile.json", "calibration.json"):
    print(name, (run / name).read_bytes() == (study / "showcase" / name).read_bytes())
~~~

## 不运行模型也能核查

在仓库根目录用标准库从已发布的 400 行 CSV 重新算第一项比较。accuracy 为 0 到 1 的比例，净差单位为百分点。十轮内每个测试集的分母不变。不要用表内已经舍入到两位的百分数直接相减。

~~~python
import csv
from statistics import mean

with open("study/showcase/metrics.csv", encoding="utf8") as f:
    rows = list(csv.DictReader(f))
for ds in ("CLINC150", "BANKING77"):
    a = {(int(r["seed"]), r["method"]): float(r["accuracy"])
         for r in rows if r["dataset"] == ds and r["k"] == "4"}
    diff = [100 * (a[s, "R"] - a[s, "P"]) for s in range(127, 137)]
    print(ds, round(mean(diff), 2), sum(x > 0 for x in diff))
~~~

输出依次为 CLINC150 的 −3.25、0 和 BANKING77 的 −2.69、0。进一步核对时，在复算目录打开 CLINC150-pairs.csv，找 127-18088 和 127-18002，分别对应一次纠正和一次新增错误。通过 [附录 B](manuscript/records.tex) 可以找回数组下标与分母。

## 哪些问题仍然开放

测试只覆盖一种编码器、英文闭集意图和固定测试数据，未证明跨语言迁移或预训练语料与基准完全无重合。不能把十轮预测当作十个独立任务。更换运行库与硬件可能改变浮点边界，复算入口要求逐条分类预测与已核稿版本一致，部分概率指标按报告精度核对。对新任务应重新锁定方案并独立审阅。

项目自行编写的代码和文档采用 [MIT](../LICENSE)。数据、模型与工具按各自上游条款使用。仓库不分发原始语料和模型权重。示范稿仅供研究训练，不能以个人名义直接提交申请学位。
