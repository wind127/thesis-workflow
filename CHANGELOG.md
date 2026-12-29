# Thesis Workflow 1.0.0

在一套开源项目中对照两篇 85 页中文研究，查阅实验原始判决、图表、成稿、独立 AI 审阅与复现步骤。

- [计算机视觉](https://github.com/wind127/thesis-workflow/tree/1268da89254dc8f782076506476edbec79de2180/vision)比较长尾图像分类的 480 组主实验结果，追加 40 个等训练总量对照。CIFAR-100 的跨集合重复图像另作严格剔除，保留 9,986 条测试记录。
- [自然语言处理](https://github.com/wind127/thesis-workflow/tree/1268da89254dc8f782076506476edbec79de2180/study)比较少样本文本分类中的 400 组结果，复算 151.6 万个预测位置。
- [通用入口](https://github.com/wind127/thesis-workflow/blob/1268da89254dc8f782076506476edbec79de2180/docs/project.md)支持受信任项目的配置、原始输入校验、分阶段运行与断点续跑。另附[可选 Skill](https://github.com/wind127/thesis-workflow/blob/1268da89254dc8f782076506476edbec79de2180/docs/skill.md)。
- [独立故障测试](https://github.com/wind127/thesis-workflow/tree/1268da89254dc8f782076506476edbec79de2180/evaluation/vision)首次检出 17/18，修复后同题回归 18/18，两轮各 5 个正常对照均通过。首次成绩与回归成绩分开记录。

解压各自的排版包后，在包含 main.tex 的目录运行三遍 XeLaTeX。完整研究的输入清单与脚本见源代码。重建命令使用已经撰写的章节。换题需另做研究设计、程序实现与写作。AI 评阅只供复核，没有学位评审效力。

代码与原创文档按 MIT 发布。数据、模型与引用材料依各自条款使用。

## Reproduce version 1.0.0

Use the [source revision for this release](https://github.com/wind127/thesis-workflow/tree/1268da89254dc8f782076506476edbec79de2180). Choose the vision or NLP typesetting archive, compare its SHA-256 digest with [SHA256SUMS](SHA256SUMS) and extract it into a new folder. Install XeLaTeX with Chinese language support. Run these three passes from the directory containing `main.tex`.

```sh
xelatex -interaction=nonstopmode -halt-on-error main.tex
xelatex -interaction=nonstopmode -halt-on-error main.tex
xelatex -interaction=nonstopmode -halt-on-error main.tex
```

Open `main.pdf` and check the 85-page thesis. Inspect `main.log` for missing fonts or unresolved references. Typesetting uses the supplied chapters. For the experiment inputs and scripts, see the [vision study](https://github.com/wind127/thesis-workflow/tree/1268da89254dc8f782076506476edbec79de2180/vision) or [NLP study](https://github.com/wind127/thesis-workflow/tree/1268da89254dc8f782076506476edbec79de2180/study). AI reviews carry no institutional authority.
