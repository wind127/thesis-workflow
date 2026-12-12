# 从 CIFAR 原图到中文论文

[阅读成稿](showcase/main.pdf) · [下载排版源文件](showcase/latex-source.zip) · [预案](plan.md) · [评审后补充试验](amendment.md) · [盲测与评审](../evaluation/vision/README.md)

**研究问题**　各类图像的训练数量最多相差一百倍时，只改判决能找回多少误分图像？如果重新分配同样的训练名额，差距还在吗？

这是一项固定表征的分类实验。特征来自预训练的 [ResNet-18](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.resnet18.html) 与 [MobileNetV2](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.mobilenet_v2.html)。只训练线性分类头。读者可在三个层次上核对它。

## 约一分钟的离线检查

从仓库根目录运行。使用已激活的 Python 3.10 或 3.11 虚拟环境。路径 `local/` 已被 Git 忽略。若使用 Windows，请在 PowerShell 中运行。

~~~shell
python -m pip install numpy==1.26.4 PyMuPDF==1.25.5
python -X utf8 vision/check.py vision/showcase
python -X utf8 vision/diagnose.py vision/showcase
~~~

第一条检查命令先比对[发布文件摘要](showcase/manifest.json)，再分别复核主实验、补充分析和源码包。第二条回放抽样和分类误差细节。两者都不加载模型，也无需 TeX。可以用 [metrics.csv](showcase/metrics.csv) 逐行筛选。以 `dataset=C100, backbone=R18, ratio=100, seed=41` 为例，读 LA 与 CE 两行的 macro，相减得到该轮的差值。再算另外四个种子的差值，五轮均值为 12.78 个百分点。

## 只编译论文

从 [ZIP](showcase/latex-source.zip) 解压到空目录，在该目录运行以下命令三次，直至目录、书签和交叉引用稳定。使用含 ctex、Fandol 和 TikZ 的 TeX Live，实测版本为 2022。图表与结果表均在压缩包中，无需 Python。

~~~shell
xelatex -no-shell-escape -halt-on-error -interaction=nonstopmode main.tex
~~~

在仓库中修改论证请改 [book/](book/) 的权威源。修改统计或图形请改 [build.py](build.py)。展示目录里的 main.tex 仅用于核对主入口，单独下载它不足以编译。

## 从原始输入开始

准备 XeLaTeX。建议新建独立环境并使用 Python 3.10。下面给出与实测一致的 CUDA 12.1 轮子。纯 CPU 可将安装源末尾的 cu121 改成 cpu，仍使用同一参数和计算路径。未做完整 CPU 耗时或跨硬件逐位验证。

~~~shell
python -m pip install torch==2.2.2 torchvision==0.17.2 --index-url https://download.pytorch.org/whl/cu121
python -m pip install -r vision/requirements.txt
python -X utf8 tools/project.py vision/project.json local/vision-01
~~~

[配置](project.json)依次核验输入、提取特征并训练、匹配重复像素、重训等总量对照、生成图表及三遍排版，最后复核。首次下载约 400 MB，包含[两套官方二进制档案](https://www.cs.toronto.edu/~kriz/cifar.html)和两份模型参数。仓库不分发原始图片与权重。模型与数据的使用遵循各自上游条款。训练环境建议另留数 GB 空间与数 GB 可用内存。默认检测 CUDA，本次使用 GTX 1650 Ti。命令不调用外部写作服务，复用随仓库提供的章节，**换题需要为新研究实现自己的训练、评价与写作步骤**。

若已有可信文件，可按 [assets.json](assets.json) 的键名放在 `local/vision-cache/`。每个文件必须符合清单里的 SHA-256。下载中断后可续传。服务器返回 HTTP 416 时，程序会在下一次重试时从头请求该文件，校验通过后才移入正式缓存。若正式文件的摘要不符，程序会停止。请先核对来源，将有问题的文件单独移出缓存，再用下方命令续跑。特征按训练脚本摘要缓存，仅复用侧边校验值一致的文件。需要重新编码时在全新克隆中只放四份原始输入。调整设备或依赖后也请使用独立缓存。运行中断后可在相同配置下接续。

~~~shell
python -X utf8 tools/project.py vision/project.json local/vision-01 --resume
python -X utf8 evaluation/vision/crosscheck.py local/vision-01 local/vision-cache
~~~

第一条在已完成阶段核对摘要，重新执行末尾审计。第二条从官方图像重新确认重合和成员，另以自动微分重训一个条件的五个头，核对八万次判决。加 `--no-fit` 可跳过这个独立重训。不同 GPU、数学库及舍入误差可能导致少数临界判决变化。正文中的结论对应随仓库发布的这一次实验，运行结果变动时应回看文字，不应静默沿用。

## 记录怎么读

| 记录 | 内容 |
|---|---|
| [C10.npz](showcase/C10.npz) 与 [C100.npz](showcase/C100.npz) | 两库各有 train、counts、rank、labels、truth、pred。pred 形状为 2 × 3 × 5 × 8 × 10000。轴的顺序见下文及附录 B。 |
| [control.npz](showcase/control.npz) | 事后等总量训练掩码及 40 组预测，独立于主试验 |
| [detail.json](showcase/detail.json) | 五轮合计纠错、频次十分组、先验重加权、两种剔除规则及逐类实例 |
| [extension.json](showcase/extension.json) | 覆盖分解与等总量对照。macro 末轴依次为全量 CE、近均衡 CE、长尾 CE、长尾 RS、长尾 LA |
| [训练计时](first-training.json) | 首次全量的设备、训练程序摘要和分段用时，另有[缓存重建计时](showcase/training.json)和[短跑记录](pilot.json)。机器负载影响实际耗时 |
| [程序](train.py) 与 [补充训练](control.py) | 数据加载、共享表征、并行训练和后处理实现 |

预测轴依次为 R18/MV2，长尾比 1/10/100，种子 41–45，策略 CE/W05/W/RS/FL/LA05/LA/LA15，官方测试行号。控制实验不含比例 1。头部和尾部按每轮原始排列各取五分之一。类别编号从 0 开始，排名随种子改变。测试样本真实标签不随种子变化。

在十类库 CIFAR-10 中未发现完全相同的像素跨集合重合。百类库 CIFAR-100 的官方完整测试集含 10 个命中训练池的测试行，另有两对测试内同图异标。主表保留协议要求的原始结果，独立性判断同时查阅严格剔除后的 9,986 行。未排查近似副本和预训练集合。不要把 480 万个预测位置当成 480 万幅独立图像。
