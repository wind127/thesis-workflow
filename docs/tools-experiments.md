# 实验工具怎么用 · 从设计对照到复算系统日志

回到[实验步骤](02-experiments.md) · [实验记录单](../templates/experiment.md) · [合成零件案例](../examples/README.md)

论文中有三类工作常被写成同一句“使用了某项目”。下面分别说清读过哪些方法、改过哪些实现、哪些工具实际处理了数据。示例沿用仓库的合成零件，涉及训练的情境是假设的扩展。原论文的数据、代码和成绩保留在作者本地。

## 设计实验时，先找一个能推翻解释的对照

这六个开源项目作为 [Git 子模块](https://git-scm.com/docs/git-submodule)固定在论文工程中。表中链接直达当时阅读的版本。作者把其中的检查方法用于方案设计、评议与选型，训练和计分另由自己的程序执行。复用时按问题打开一行即可，无需安装六套环境。

| 要做的决定 | 当时参考的项目或技能 | 在论文中怎样用 | 换成零件检测，可以这样做 |
| --- | --- | --- | --- |
| 文献里的做法能否迁移 | [HKUDS AI-Researcher · Level 2](https://github.com/HKUDS/AI-Researcher/blob/6183315df2d475fbfd123ea7a0756cc54a632d57/README.md) | 从原文提取一个可实现的运算，逐项比对输入、可用监督和验证对象 | 原方法按一段连续读数计算均值。现有记录只有一个点时，先写明缺少哪些输入 |
| 什么观察会动摇主张 | [ARIS · experiment-plan](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep/blob/ae2e4ae49d12ed8cce01f4927c43c7ade97271df/skills/experiment-plan/SKILL.md) | 给每项机制解释配一组能削弱它的比较，曾调换计算与汇总的次序 | 若声称同一零件的两项读数必须配合，固定模型，打乱第二项的配对并复测。变化很小就要重新审视解释 |
| 分母到底是什么 | [Scientific Agent Skills · experimental-design](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/experimental-design/SKILL.md) | 在同一成员上配对。若多轮测试复用查询集，单列变化来源 | 两条规则都看 12 件，按 12 对比较。换五次训练种子仍只有 12 件测试零件 |
| 还有没有更简单的解释 | [Supervisor-Skills · idea-evaluator](https://github.com/HKUSTDial/Supervisor-Skills/blob/364d96236dab51eacbeb45bcfb56ebd7e3938d5c/skills/idea-evaluator/SKILL.md) | 排查参数量增加、恒定权重等替代解释 | 自适应加权优于单传感器时，追加等权平均，区分增加输入与学习权重的影响 |
| 怎样让消融可以比较 | [AI-Research-SKILLs · ml-training-recipes](https://github.com/Orchestra-Research/AI-Research-SKILLs/blob/773a52944ba4747a18bd4ae9ade53fff041adcbc/10-optimization/ml-training-recipes/SKILL.md) | 复查初始化、掩码、参数量、选模数据和训练预算 | 关掉辅助损失后重新训练，沿用相同的种子清单、轮次上限和早停规则 |
| 哪个候选值得全量跑 | [karpathy/autoresearch · program.md](https://github.com/karpathy/autoresearch/blob/228791fb499afffb54b46200aca536f79142f117/program.md) | 固定评价入口和筛选预算，记录基线、失败尝试及取舍原因 | 假设每套模型先用同一种子短训 10 轮。预先约定验证指标与并列规则，选择完成后再跑多种子 |

**实际填一行。** 写下“乙比甲多判对一件”，再填“甲用 x，乙同时改用 x + y 与新的阈值”。现有比较只能评价整套规则。要单独解释第二项读数的贡献，应另设固定决策方式的输入对照。上表的打乱配对还需要检查是否制造了不合理组合。

## 跑基线时，分清公开实现和本地适配

- [FS-Net 作者实现](https://github.com/WSPTTH/FS-Net/tree/526bb76b72a095e5ed88c59983a7bc6a174a4ec3)提供序列编码、重构和分类的参照。实际运行沿用已有的 PyTorch 适配版，在本次划分上重新评估。迁移时可拿一条长度为 3、补齐至 5 的假设序列，检查重构损失是否只统计前三个有效位置，再核对分类输出是否对应本次类别清单。
- 另一项 [TAM 比较的原论文](https://www.usenix.org/conference/usenixsecurity23/presentation/shen-meng)用于核对方法定义。运行时使用校验过的模型源文件和本地输入适配，重新训练。对照表把“沿用原实现”“重写输入转换”“本次重新选参”分列。这里能追溯到论文和本地缓存，未把同名网络仓库认作当时的下载来源。
- [scikit-learn 的 Pipeline](https://scikit-learn.org/stable/modules/generated/sklearn.pipeline.Pipeline.html)用于把预处理与分类器放进同一次拟合。实验中既有缩放后用支持向量机分类的比较，也有随机森林基线。迁移示例为 `Pipeline([("scale", MinMaxScaler()), ("model", SVC())])`，三个类分别从 `sklearn.pipeline`、`sklearn.preprocessing`、`sklearn.svm` 导入。只在训练成员上调用 `fit`，用验证成员选参。
- [NumPy](https://numpy.org/doc/stable/reference/generated/numpy.load.html)用于缓存数组和复算。加载数值型归档可用 `with np.load("features.npz", allow_pickle=False) as data:`，在块内先比对 `data["ids"]` 与冻结成员，再读特征。这里的文件名和键名由自己的导出程序约定。
- [SciPy 稀疏矩阵](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.csr_matrix.html)保存非零特征，减少为大量零值分配的空间。例如 `from scipy.sparse import csr_matrix` 后，`csr_matrix([[0, 2, 0], [1, 0, 0]]).nnz` 为 2。复用时必须保留训练时的列编号和成员顺序。
- [joblib](https://joblib.readthedocs.io/en/stable/generated/joblib.dump.html)保存已拟合的基线，便于区分重新计分和重新训练。比如在本轮新建的输出目录里调用 `joblib.dump(model, "model.joblib")`，同时保存软件版本、训练成员和参数，另存逐件预测。只加载来源可信的模型文件。

## 性能与续跑，先量一个完整任务

| 环节 | 实际用途 | 可以怎样复用 |
| --- | --- | --- |
| 本地定时与显存 | 用 [perf_counter](https://docs.python.org/3/library/time.html#time.perf_counter)分段计时，用 [nvidia-smi](https://docs.nvidia.com/deploy/nvidia-smi/index.html)查设备和资源占用 | 在有 NVIDIA 驱动的机器上运行 `nvidia-smi --query-gpu=name,memory.used,utilization.gpu --format=csv -l 1`，按 Ctrl+C 停止。采样可能漏掉瞬时峰值。测 CUDA 耗时应在计时区间两端[同步](https://docs.pytorch.org/docs/stable/generated/torch.cuda.synchronize.html) |
| CPU 特征处理 | 用 [Numba](https://numba.readthedocs.io/en/stable/user/5minguide.html)编译重复的序列切分与特征计算，重复分析共用已算好的结构 | 给纯数组函数加 `@njit(cache=True)`，在脚本里先用短序列核对空输入、单项和边界，再分开记录首次编译和后续运行时间 |
| 批量训练与推断 | 用 [PyTorch](https://docs.pytorch.org/docs/stable/generated/torch.bmm.html)在 GPU 上批量计算，另保留逐样本预测供核查 | 如 `torch.bmm(adj, features)`，形状依次为 `[B,N,N]` 与 `[B,N,D]`，得到 `[B,N,D]`。小批量逐项比对 `adj[i] @ features[i]` 与批量输出，然后再扩大批量 |
| 长任务与回传 | 用 [Google Colab](https://research.google.com/colaboratory/faq.html)执行多种子任务，生成的笔记本提供 [Google Drive](https://developers.google.com/workspace/drive) 可选备份。回传压缩包后在本地核对任务和模型 | 仅上传有权放到云端的材料。将任务、配置、种子组成唯一键，每项结束写出预测和完成记录。恢复时核对成员与文件哈希，缺项才补跑。云端服务与开源库分别管理 |

在本地先用一个种子短训、依据实测时间决定是否转到云端。运行前后都记录代码版本和依赖。若改变精度或并行方式，核对样本顺序、预测差异和最终指标，保留原有参照。对速度的判断应计入数据加载、验证和输出。

**把一次长实验交给 Colab。** 有一轮把五个种子的任务整理为压缩包、笔记本和运行说明。下面用公开案例演练其中的文件核对，避免把半次运行当作已完成。

1. 本地先跑通一项，列清输入、任务号、参数、软件版本和本轮输出目录。用[文件摘要](08-tools.md#给一次修改留下可复查的版本)登记输入。实际任务按实测耗时安排，原项目习惯把预计超过 30 分钟的任务转到云端。这个界限取决于设备与数据权限。
2. 练习时只上传公开的 `examples/report/paired.csv`。在 Colab 工作目录里，运行下方单元，用 [hashlib](https://docs.python.org/3/library/hashlib.html) 核对上传前后的字节。真实工程里同时检查包内成员、配置和依赖。使用 Drive 时确认备份目录可读写，再记录最近一次成功同步到哪项。
3. 假设五个任务中，前两个的结果和摘要都能复核，第三个只有临时文件。恢复时保留前两个，检查第三个是否有匹配的检查点，再排后续任务。回传后按任务号和成员逐项复查，记录只做过打包、已运行和已验收的区别。

~~~python
import hashlib
from pathlib import Path

data = Path("paired.csv").read_bytes()
print(len(data), hashlib.sha256(data).hexdigest())
~~~

## 从预测到系统，独立核对两次

第一步用 [scikit-learn 的 f1_score](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.f1_score.html)独立复核逐件预测。下例从仓库根目录运行，读取[配对表](../examples/report/paired.csv)。可使用独立的 Python 3.10 环境，执行 `python -m pip install numpy==1.26.4 scipy==1.12.0 scikit-learn==1.4.2`。只有这个扩展示例需要这些包，仓库主示例仍可直接用标准库运行。

~~~python
import csv
from pathlib import Path

import numpy as np
from sklearn.metrics import f1_score

with Path("examples/report/paired.csv").open(encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))
assert len(rows) == len({r["id"] for r in rows}) == 12
truth = np.array([r["label"] for r in rows])
for key in ["A", "B"]:
    pred = np.array([r[key] for r in rows])
    score = f1_score(truth, pred, labels=["合格", "不合格"],
                     average="macro", zero_division=0)
    print(key, int((truth == pred).sum()), round(score, 4))
~~~

预期输出为 `A 8 0.6667` 和 `B 9 0.7483`。中间一列是判对的件数。末列是两类 F1 的算术平均，和主示例使用的准确率分列报告。给出类别清单是为了让缺类时的处理可以复查。

第二步核对系统日志。当时用 [Python 的本地 HTTP 服务](https://docs.python.org/3/library/http.server.html)展示处理结果，用 [SQLite](https://docs.python.org/3/library/sqlite3.html)保存批次和逐条预测，另外记录预处理、识别、写库各阶段的耗时。以下代码接在上一段后面，用内存表演示一次批次汇总。

~~~python
import sqlite3

db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE log (id TEXT PRIMARY KEY, truth TEXT, pred TEXT)")
db.executemany("INSERT INTO log VALUES (?, ?, ?)",
               [(r["id"], r["label"], r["B"]) for r in rows])
print(db.execute("SELECT count(*), sum(truth = pred) FROM log").fetchone())
db.close()
~~~

预期为 `(12, 9)`，即收到 12 件，规则乙判对 9 件。这里从同一张配对表填库，只演练汇总。实际复核要把系统独立生成的日志按批次和成员逐件连接到离线预测，查缺失、重复和不一致。两侧总数相同仍可能在不同零件上出错。若只测了离线回放，吞吐量应注明回放输入与计时起止点。
