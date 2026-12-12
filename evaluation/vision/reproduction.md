# 1.0.0 匿名复现记录

[版本及附件](https://github.com/wind127/thesis-workflow/releases/tag/v1.0.0) · [源代码树](https://github.com/wind127/thesis-workflow/tree/1268da89254dc8f782076506476edbec79de2180) · [Linux 测试与发布日志](https://github.com/wind127/thesis-workflow/actions/runs/48970899191) · [复跑命令](../../vision/README.md)

2026 年 12 月 12 日。用禁用 Git 凭据的浅克隆检出版本提交 `1268da89254dc8f782076506476edbec79de2180`，运行 git fsck。工作区内只预置[四份公开原始输入](../../vision/assets.json)，两份官方图像档案和两份模型权重，不复制特征、拟合结果或实验目录。沿用本机已安装的 Python 3.10.5、PyTorch 2.2.2+cu121、torchvision 0.17.2+cu121、NumPy 1.26.4、GTX 1650 Ti 与 XeLaTeX。未测试从裸机安装或另一块 GPU 的数值一致性。

## 本次验收

1. 先执行 `python -X utf8 vision/check.py vision/showcase` 核对仓库随附的发布件。
2. 执行 `python -X utf8 tools/project.py vision/project.json local/repro`。训练日志中四个特征缓存均未命中。再加 `--resume`，前五阶段核验通过后跳过，末尾审计重新执行通过。Git 工作区保持干净。
3. 对两份主实验 NPZ 的六个数组和控制实验 NPZ 的四个数组进行同名逐元素比较，全部相同。包括 480 万个主实验预测与 40 万个等预算预测，以及训练成员、标签和排序。另核对 CSV、两份 JSON、主入口和基线表的内容，一致。
4. 比较两份 PDF，均为 85 页，59 个书签及逐页提取文字一致，PyMuPDF 在 120 dpi 下逐页渲染，无不同页。二进制 PDF 摘要不同，未声称排版文件逐字节可复现。在空目录只解压发行 ZIP，离线执行三遍 XeLaTeX，提取文字和书签也一致。
5. 从公开 Release 下载两篇 PDF 与两个 ZIP，逐件比对 SHA-256，均与本地发布文件一致。另有[文本分类案例的复现范围](../../study/README.md)。

| 阶段 | 本机单次秒数 |
|---|---:|
| 核验输入 | 8.00 |
| 重新编码与主实验 | 225.20 |
| 像素重合检查 | 13.95 |
| 40 个补充分类头 | 53.11 |
| 汇总、作图、三遍编译 | 140.77 |
| 最终审计 | 14.23 |

时间来自首次完成的六个阶段记录，约 7 分 35 秒，随设备负载变化。**不包括安装依赖、下载、选题、读文献、写程序、首稿创作和多轮审阅。** 首版流程无法直接开展新题，AI 助手在本次研发中编写了新方案与章节。命令重建研究结果和稿件，未对任意新题的自动写作能力作出验证。

Windows 与 Linux 各运行 79 项测试，各 78 项通过、1 项跳过。Windows 上不能创建测试符号链接，Linux 跳过 Windows 专有的目录联接测试。两端还复核了旧示例 50 项发布检查、视觉案例与两遍 23 例的故障测试。两版审计器在成稿上的表现与留出记录逐项相符。详见[盲测记录](README.md)。

## 附件指纹

将[校验清单](../../SHA256SUMS)与 [v1.0.0 的四个附件](https://github.com/wind127/thesis-workflow/releases/tag/v1.0.0)放在同一目录，保留原文件名。Linux 上执行 `sha256sum -c SHA256SUMS`，macOS 上执行 `shasum -a 256 -c SHA256SUMS`。在 Windows PowerShell 中可运行以下命令。GitHub 自动生成的仓库归档不在清单内。

~~~powershell
Get-Content -LiteralPath .\SHA256SUMS | ForEach-Object {
    $expected, $file = $_ -split '  ', 2
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $file -ErrorAction Stop).Hash
    if ($actual -ne $expected) { throw "SHA-256 mismatch for $file" }
    "OK  $file"
}
~~~

| 文件 | SHA-256 |
|---|---|
| vision-thesis.pdf | `2ce9c6f88925504997b5131be2d9776521872b9522e31bd29c7f678ce1507b39` |
| vision-source.zip | `c585a9389770ccf1d0b0f247615dd014f561c2890bef7c4ad4413c902476d2e6` |
| nlp-thesis.pdf | `637f24c741dd82ce689fb518717cfc3f3d4868e4087cb3edd30f4bd97724cc2d` |
| nlp-source.zip | `2f4f70e10880b00bcda7269354f08aab4dbac57b53c14e417997c5ad32337096` |

匿名克隆中新排的视觉 PDF 为 `ca545f74698a1a04bfd9f4f73faa3ed0074b4eba9d1b5a5e08e62fba4d76be78`。文件摘要用于校验同一份下载，重新排版后应检查内容。
