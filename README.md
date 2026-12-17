# Thesis Workflow

**A gap of 0.26 percentage points in macro F1 hid 8,814 disagreements. What belongs in the results section?**

[简体中文](README.zh-CN.md) · [Set up your workspace](#set-up-your-workspace) · [Start your own study](#start-your-own-study) · [Optional Codex skill](skills/thesis-workflow/SKILL.md) · [MIT](LICENSE)

For graduate students turning experiment logs into a thesis. Trace the numbers from individual predictions to a figure, a paragraph and a reviewer's question. Each of the two 85-page Chinese studies includes an English abstract, editable XeLaTeX sources and reproducible checks.

[![Revised image classification study with its cover, run-level comparisons and matched-budget controls.](editions/vision/preview.png)](editions/vision/thesis.pdf)

**Start on [PDF pages 46–47](editions/vision/thesis.pdf).** On long-tailed CIFAR-100, weighting alone got 1,953 of those disagreements right and resampling alone got 2,041 right. Both missed the other 4,820. The [paired analysis](docs/long-form.md) follows ResNet-18 across five runs on the same test images.

## Set up your workspace

**One-step setup prompt** for a coding agent with local terminal access

```text
Use https://github.com/wind127/thesis-workflow to set up and verify my thesis workspace, asking only for missing settings.
```

Use Git and Python 3.10+ in a private local directory. No model, API key or LaTeX installation is required. Choose fresh paths if the tool repository or workspace already exists. Keep earlier files and settings intact.

```shell
git clone https://github.com/wind127/thesis-workflow.git
cd thesis-workflow
python -X utf8 tools/workflow.py init ../my-thesis
python -X utf8 tools/workflow.py brief
```

Check that `brief` lists writing tasks and `my-thesis` contains `plan.md`, `section.md`, `AGENTS.md` and `writing-checklist.md`. Return the absolute paths of the tool repository and `plan.md`. Do not search for, read or upload manuscripts during setup.

Open `my-thesis/plan.md` and write down a research question, the evidence you have and a result that would challenge your conclusion. The [Codex Skill](docs/skill.md) is optional.

## Try a project without downloading a model

Optionally run this synthetic example from the tool repository. It estimates energy from a power curve and checks the values against an analytic integral.

```shell
python -X utf8 tools/project.py examples/mini-study/project.json local/first
python -X utf8 tools/project.py examples/mini-study/project.json local/first --resume
```

Open `local/first/report.md` and look for **104.000 Wh**. With unchanged inputs and outputs, the second run skips the first two stages and checks all eight estimates again. Read each new project's configuration and Python stages before running them. The runner does not sandbox scripts.

## Two worked studies

The table links to the **revised editions**. The rebuild guides and v1.0.0 checksums cover the original experiments and papers. [Compare both editions](editions/README.md), [inspect paired AI readings](evaluation/writing/reading.md) or [plan a section](docs/long-form.md). The new editions reuse the public measurements. These are learning materials and have no degree approval.

| Study | Revised papers | Original build | Inspect the evidence |
|---|---|---|---|
| Long-tailed image classification | [PDF](editions/vision/thesis.pdf) · [TeX](editions/vision/latex-source.zip) | [Guide](vision/README.md) | [480 runs](vision/showcase/metrics.csv) · [Independent review](evaluation/vision/README.md) |
| Few-shot intent classification | [PDF](editions/study/thesis.pdf) · [TeX](editions/study/latex-source.zip) | [Guide](study/README.md) | [400 runs](study/showcase/metrics.csv) · [Regression tests](evaluation/report.md) |

[Release 1.0.0](https://github.com/wind127/thesis-workflow/releases/tag/v1.0.0) · [Reproduction log](evaluation/vision/reproduction.md) · [SHA-256 checksums](SHA256SUMS) · [CI](https://github.com/wind127/thesis-workflow/actions/workflows/vision-v1.yml)

## Audit a published study offline

~~~shell
python -m pip install numpy==1.26.4 PyMuPDF==1.25.5
python -X utf8 vision/check.py vision/showcase
python -X utf8 evaluation/vision/replay.py
~~~

The first blind run detected 17 of 18 injected errors and accepted all five valid controls. The missed case removed a running header while leaving the abstract heading intact. The updated checks caught all 18 on replay. These are separate outcomes on the same fixed suite.

The visual study also exposed a limitation in the official split. Ten CIFAR-100 test rows matched training pixels and two pairs of test images carried conflicting labels. The main comparison retained its direction after removing all 14 rows. See the [independent method audit](evaluation/vision/method-review.md).

## Check the numbers in the text study

With just four examples per intent, switching from unit prototypes to ridge regression fixed 872 predictions on CLINC150 and introduced 2,336 new errors. Mean accuracy fell from 84.45% to 81.20%. On BANKING77 it fell from 74.16% to 71.48%, with 1,444 corrections and 2,271 new errors. Counts cover ten runs on each test set.

[Trace a single error in Chapter 5](editions/study/manuscript/results.tex) or run the [claim checker](docs/claims.md) to compare the four means in the original table below and the manuscript with the [400 experimental records](study/showcase/metrics.csv).

```sh
python -X utf8 tools/claims.py evaluation/claims.json --root .
```

<details>
<summary>Original Chinese table used by the claim checker</summary>

| 四例分类的十轮均值 | 单位原型 | 岭回归 | 换用岭回归后纠正 | 同时新增错误 |
| --- | ---: | ---: | ---: | ---: |
| CLINC150 | 84.45% | 81.20% | 872 次 | 2,336 次 |
| BANKING77 | 74.16% | 71.48% | 1,444 次 | 2,271 次 |

</details>

## Start your own study

Follow the [project interface](docs/project.md) to supply the experiments, reporting code and checks appropriate to the research question. AI agents designed and wrote the studies during development. The commands regenerate results and typeset the supplied manuscripts. A new study requires its own research design, writing and critical review. Neither example has been evaluated for a degree.

New workspaces include a [Chinese thesis writing standard](docs/writing-standard.md) and a [31-point review checklist](docs/writing-checklist.md). Run `python -X utf8 tools/workflow.py brief` to list section types. The command prints writing, revision or review instructions without reading your manuscript.


The [workflow guide](docs/00-workflow.md) brings together nine guides, eleven worksheets and 27 sets of prompts. Follow the [worked example](examples/README.md) from raw readings through the review, or go straight to the [sample report](examples/report/report.md).

<details>
<summary>Browse the original Chinese materials</summary>

[9 篇指南](docs/00-workflow.md) · [11 份工作表](templates/) · [27 组协作提示词](prompts/)

</details>
