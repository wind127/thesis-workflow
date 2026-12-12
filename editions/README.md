# 两篇论文的写作修订与复核

两篇研究都用已有公开记录重新组织论证。原版来自同一仓库，原始数据、指标、发布附件和旧评测继续保留。两版均为 AI 辅助完成的中文研究示范，不代表任何学校的正式论文或答辩结果。

| 课题 | 本轮论文与完整排版文件 | 逐章阅读 | 原版与实验 |
| --- | --- | --- | --- |
| 长尾图像分类 | [85 页 PDF](vision/thesis.pdf) · [LaTeX ZIP](vision/latex-source.zip) | [章节源码](vision/manuscript) | [原版](../vision/showcase/main.pdf) · [实验指南](../vision/README.md) |
| 少样本意图分类 | [85 页 PDF](study/thesis.pdf) · [LaTeX ZIP](study/latex-source.zip) | [章节源码](study/manuscript) | [原版](../study/showcase/thesis.pdf) · [实验指南](../study/README.md) |

## 建议先读四处

页码指 PDF 文件页，封面算第一页。可先读摘要，再跳到结果页核对同一句话的适用条件。

| 文件页 | 需要核实的判断 | 核查路径 |
| --- | --- | --- |
| 图像 46–47 | 五轮平均得分接近，两个分类器的判决也接近吗 | 在百类 R18 强长尾条件下按轮与测试行配对。8,814 对不同判决中仅加权正确 1,953 对，仅重采样正确 2,041 对，两者都错 4,820 对。净差 88 次只统计判对次数。见[逐图记录](../vision/showcase/C100.npz)与[分节示范](../docs/long-form.md) |
| 图像 61–62 | 改变测试集构成后，哪个判断发生了反转 | 第 6.6 节先定义经验先验，再按轮加权逐类召回率。反转的是准确率排序。没有重新采集目标图像，推算时假定类内召回率不变 |
| 文本 54–56 | 某项误判从 51 次降到 21 次，究竟纠正了多少 | 表 5.8 和表 5.9 对读。原 51 次中 8 次转对，25 次转成别的错误，18 次仍错向原类。另有 3 次转入该错误方向。十轮共用测试记录。见[第五章](study/manuscript/results.tex) |
| 文本 62、72 | 额外标注对校准有多大作用 | 对照不新增标注的固定尺度。两组负对数似然已由 4.496、3.905 降到 0.565、0.935。每类另取十例校准后为 0.535、0.927。见[补充实验](../study/showcase/sensitivity.json) |

## 本轮评阅

选取中英文摘要、研究背景、两章开头、结果段及邻段、第六章小结与第七章总结。两位 AI 评阅者按相反的左右顺序对读同题两稿。图像送评稿得 91.5 和 90.5 分，文本送评稿均为 89 分。见[原版分数、分歧和局限](../evaluation/writing/README.md)与[八项评分办法](../evaluation/writing/reading.md)。

文本稿评分后只改了两处。第 54 页把分母指明为按真实标签归组的十轮测试记录总数，第 72 页删去重复解释。可据[逐句记录](../evaluation/writing/after-reading.json)恢复送评文本。复算程序核对还原后的输入指纹，分数只属于原送评片段。图像稿未再改动，摘要仍较密，结尾有重复列举模型名称的地方。

两篇第 3 至 6 章均以一个自然段引入，章末各以一个自然段收束。行数不设为合格条件。图表沿用原实验。此轮重排并复核已发布记录，没有重训模型。文本逐例转移对照来自原研究中已排出的表格，汇总表不能替代从模型输出独立重放。未逐篇重读全部文献，也未覆盖其他学科、真实学校格式或人工送审。

## 重建与核对

直接排版可将本轮 ZIP 解压到新目录，按包内说明运行三遍 XeLaTeX。需要修改章节时，以本目录下各自的 `manuscript` 为入口。构建程序读取对应原版 `showcase/latex-source.zip`，按相对路径换入修订章节和版本标记，保留图、表和其余排版材料。请勿把旧实验命令生成的原版 PDF 当作本轮修订稿。

用 Python 3.11，在仓库根目录运行以下命令。离线检查在安装[依赖](../study/requirements.txt)后可执行，不需要 TeX。

~~~shell
python -m pip install -r study/requirements.txt
python -X utf8 tools/edition.py check
python -X utf8 evaluation/writing/reading.py
~~~

重建另需装有 ctex、TikZ 与 Fandol 的 TeX Live。输出目录必须为新目录，保存三遍排版日志、PDF、源码包和中间文件。仅编译信任的源码。

~~~shell
python -X utf8 tools/edition.py build vision local/edition-vision
python -X utf8 tools/edition.py build study local/edition-study
~~~

[文件指纹与版面记录](manifest.json)对应本轮仓库成品。PDF 中的生成时间及环境差异可能影响二进制指纹。新建目录中的重建结果检查内容与版面，不要求与发布文件逐字节相同。两篇均为 85 页，图像稿有 59 个书签，文本稿有 54 个书签。末轮编译未发现引用未定义、缺字或排版越界。存在字体脚本提示、部分行间空隙较大的提示和小于 8 磅的文字。小字号涉及上下标与图表等，页号列在清单中。逐页程序检查与全篇缩略图浏览之后，对摘要、关键结果和修订位置放大抽查。正式使用时应按实际印刷尺寸核读。

原版附件的 [SHA256SUMS](../SHA256SUMS) 和[从空缓存重建的记录](../evaluation/vision/reproduction.md)只适用于原版。
