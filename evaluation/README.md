# 怎样知道一篇可复算的论文有没有写错

[中文写作评测](writing/README.md) · [两篇写作修订稿的核验记录](../editions/README.md)

下文保留原研究的实验审计。写作能力另用新题、配对评阅和两篇长文核查，当前写作结果与原实验成绩分别记录。

**[评测结果](report.md) · [AI 独立审阅](peer-review.md) · [固定案例与判断依据](protocol.md) · [运行记录](results.json) · [示范论文](../study/showcase/thesis.pdf)**

重做一次实验得到相同的预测，仍可能把均值抄反、把图的单位写错，或者把校准用到的标签漏掉。这个项目把实验审计、文稿检查和学术评阅分开。下面的命令都在仓库根目录执行，评测使用临时目录，保留原包与原始记录。

## 先选一个入口

| 你手上的材料 | 执行命令 | 检查范围 |
| --- | --- | --- |
| 公开仓库，无模型和 LaTeX | `python tools/evaluate.py release` | 源码包、PDF、正文、图表、指标文件和仓库首页 |
| 用当前研究入口产出的完整目录 | `python tools/evaluate.py run local/paper` | 逐条预测、计数、概率统计、文稿与封存清单 |
| 完整目录和仓库，想测出错时的反应 | `python tools/evaluate.py benchmark local/paper --json local/report.json` | 上述两组、通用工具场景及故意改错的副本 |
| 自己的 CSV、TeX 或 Markdown | `python tools/claims.py evaluation/claims.json` | 按[说明](../docs/claims.md)改写[核数约定](claims.json)，核对自己的数字与上下文，只依赖标准库 |

前三种模式推荐 Python 3.12，安装 [研究依赖](../study/requirements.txt)。使用 UTF-8 终端。release 模式无需下载模型或安装 TeX。后两种模式需先按[复现指南](../study/README.md)运行最新版的 thesis 命令。旧目录缺少补充实验和检查记录，不能直接充当新评测的输入。

~~~shell
python -m pip install -r study/requirements.txt
python -X utf8 tools/evaluate.py release
python -X utf8 tools/workflow.py thesis local/paper
python -X utf8 tools/evaluate.py benchmark local/paper --json local/report.json
python -X utf8 -m unittest discover -s tests -v
~~~

前三种模式均可在结尾附加 `--json 新文件名`，已有文件不会覆盖。退出码 0 表示规定的检查通过，1 表示发现不符，2 表示未完成或参数不正确。检查中断不能当作成功拦截。明细中 checks 的空字符串表示未触发告警。正反例的 passed 表示实际反应符合预期，signals 表示哪些规则发现了问题。请使用自己生成或信任的本地目录。评测不执行受检文稿内的命令，不上传输出。

## 数字与证据怎样对齐

1. [独立数值审计](metrics.py)不导入模型训练或研究统计代码。它从两个预测数组和测试标签重算准确率、逐类计数和宏平均 F1，再核对 CSV、配对行、校准分箱和汇总表。按四元组识别实验，行数相同却遗漏一组也会失败。程序还对照运行目录外的[已核基准](../study/reference.json)。
2. [文稿与图表检查](artifacts.py)把结果绑定到摘要、结论和配对段落中的具体词句，核对 4 张表的行列、数值和应有精度。它检查 8 张生成图的轴名和数据集标识。对图 5.1 还读取矢量 PDF 的刻度、网格和有色折线，检查原图和成稿中各 40 个点与实测均值的偏差是否小于 0.02 个百分点。这一容差供坐标换算使用。其他曲线、误差线、图例对应和语义仍需目视核对。
3. 编译后再抽取关键语句，核对各章书签和文字层。展示版要求 85 页，运行目录允许排版环境造成分页差异。小于 8 pt 的字由 PDF 工具单列，公式脚标等需人工判断。发布包检查和完整实跑有重叠，不能相加当作独立样本。
4. [补充检验](sensitivity.py)用固定尺度重新计算四例原型的概率损失，另用分词序列检查跨集合重合。两次检验都在观察主结果之后设计，未修改主参数和预先指定的主比较。可单独调用 `python evaluation/sensitivity.py local/nlp local/paper`，两个位置依次为该次使用的缓存和完整运行目录。

## 哪些能力可以迁移

通用工具可以处理其他项目的工作表、单标签预测、文档索引、版本与 PDF。自定义数字检查时，从一行确切的结论起步，固定其数据键、分组、分母与显示精度。先验证正确材料，再在副本中调换两个数字，要求检查确实指出错误。

本论文的章节模板、标签、数据规模、算法、图形位置及部分关键句有专用约定。替换选题、字体或绘图后端时需重审相应规则。固定样例没有覆盖所有错误。只有预测标签时不能重建每条记录的完整概率；未检查的段落、论证充分性、创新性、真实发表或授予学位的可能性均不由自动结果决定。
