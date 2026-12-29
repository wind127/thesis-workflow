# Thesis Workflow

**English** · [简体中文](README.zh-CN.md) · [Quick start](#quick-start) · [Two worked studies](#two-worked-studies) · [Start your own study](#start-your-own-study) · [Optional Codex skill](docs/skill.md)

**Two methods finished 0.26 percentage points apart on macro F1. They disagreed 8,814 times.**

Writing a thesis from experiment logs? Follow one result from the individual predictions to the table, the paragraph and the reviewer’s question. Both 85-page Chinese studies include an English abstract, editable XeLaTeX sources and reproducible checks.

[![Revised image classification study with its cover, run-level comparisons and matched-budget controls.](editions/vision/preview.png)](editions/vision/thesis.pdf)

**[Read PDF pages 46–47](editions/vision/thesis.pdf) (printed pages 40–41).** Across five ResNet-18 runs on the same long-tailed CIFAR-100 test images, only weighting got 1,953 of those cases right, only resampling got 2,041 right and both were wrong in **4,820**. [See how to structure this analysis](docs/long-form.md).

## Quick start

Paste this into a coding assistant with local terminal access.

```text
Follow the Quick start at https://github.com/wind127/thesis-workflow in a new private folder, verify all 14 writing tasks and report the repository and plan.md paths without searching for, reading or uploading personal manuscripts.
```

### Set up your workspace

To run it yourself, start in an empty private folder with Git and Python 3.10+. Planning needs no LaTeX, model or API key.

```shell
git clone https://github.com/wind127/thesis-workflow.git
cd thesis-workflow
python -X utf8 tools/workflow.py init ../my-thesis
python -X utf8 tools/workflow.py brief
```

**Check the result.** The terminal lists 14 tasks in Chinese, including `章首` (chapter opening) and `结果分析` (results analysis). From `thesis-workflow/`, open **`../my-thesis/plan.md`**. The new workspace sits beside the repository and also contains `section.md`, `AGENTS.md` and `writing-checklist.md`. If `../my-thesis` already exists, choose a new name for the workspace.

In the plan, write down one research question, the evidence you have and one result that could overturn your claim. If you already have a draft, [choose the worksheets you need](docs/04-writing.md#已有工作区怎样采用这些规则). The [Codex skill](docs/skill.md) is optional.

To check an existing results section, print its review checklist from the repository root.

```bash
python -X utf8 tools/workflow.py brief "结果分析" --mode "复核"
```

The first line should be `# 复核 · 结果分析`. The command prints instructions in Chinese without reading or editing your draft. Use the exact Chinese task name after `brief`. Omit it to list all 14 tasks. Choose `起草` (draft, the default), `改稿` (revise) or `复核` (review) for `--mode`.

## Try a project without downloading a model

Optionally run this synthetic example from the tool repository. It estimates energy from a power curve and checks the values against an analytic integral.

```shell
python -X utf8 tools/project.py examples/mini-study/project.json local/first
python -X utf8 tools/project.py examples/mini-study/project.json local/first --resume
```

Open `local/first/report.md` and check for **104.000 Wh**. With unchanged inputs and outputs, the second run skips the first two stages and re-verifies all eight estimates. Read any new project's configuration and Python stages before running them; the runner does not sandbox scripts.

## Two worked studies

The table links to the **revised editions**. The rebuild guides and [v1.0.0](https://github.com/wind127/thesis-workflow/releases/tag/v1.0.0) checksums cover the original experiments and papers. [Compare both editions](editions/README.md) · [Paired AI readings](evaluation/writing/reading.md) · [Reproduction log](evaluation/vision/reproduction.md) · [SHA-256 checksums](SHA256SUMS). Both studies are learning materials with no degree approval.

| Study | Revised papers | Original build | Inspect the evidence |
| --- | --- | --- | --- |
| **Computer vision** — Long-tailed image classification | [85-page PDF](editions/vision/thesis.pdf) · [TeX](editions/vision/latex-source.zip) | [Rebuild guide](vision/README.md) | [480 runs](vision/showcase/metrics.csv) · [Independent review](evaluation/vision/README.md) |
| **NLP** — Few-shot intent classification | [85-page PDF](editions/study/thesis.pdf) · [TeX](editions/study/latex-source.zip) | [Rebuild guide](study/README.md) | [400 runs](study/showcase/metrics.csv) · [Regression tests](evaluation/report.md) |

## Audit a published study offline

For the image study, install the two packages once in a Python 3.12 virtual environment. The next two commands check the bundled results and replay the fault cases offline.

```shell
python -m pip install numpy==1.26.4 PyMuPDF==1.25.5
python -X utf8 vision/check.py vision/showcase
python -X utf8 evaluation/vision/replay.py
```

The first blind run detected 17 of 18 injected errors and accepted all 5 valid controls (missing a removed running header). After separating header and chapter-title position checks, replay caught all 18/18. The vision audit also exposed 10 CIFAR-100 test rows overlapping training pixels and 2 conflicting duplicate test pairs; removing all 14 kept the main comparison direction intact ([method audit](evaluation/vision/method-review.md)).

## Check the numbers in the text study

[![Few-shot text classification study cover, learning curves and reliability diagrams.](editions/study/preview.png)](editions/study/thesis.pdf)

With four examples per intent, switching from unit prototypes to ridge regression fixed 872 predictions on CLINC150 while introducing 2,336 new errors (mean accuracy fell from 84.45% to 81.20%). On BANKING77 it fell from 74.16% to 71.48%, with 1,444 corrections and 2,271 new errors across ten runs.

| 4-shot 10-run mean | Unit prototype | Ridge regression | Fixed by ridge | New errors |
| --- | ---: | ---: | ---: | ---: |
| CLINC150 | 84.45% | 81.20% | 872 | 2,336 |
| BANKING77 | 74.16% | 71.48% | 1,444 | 2,271 |

[Trace an error in Chapter 5](editions/study/manuscript/results.tex) or run the [claim checker](docs/claims.md) against the [400 records](study/showcase/metrics.csv):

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

### Check the release or rebuild the text study

To check the archived results and both revised manuscripts offline, install the [study dependencies](study/requirements.txt). The checks use the published files and require neither a model nor LaTeX.

```shell
python -m pip install -r study/requirements.txt
python -X utf8 tools/evaluate.py release
python -X utf8 tools/edition.py check
```

For a full rebuild, follow the [model, data and XeLaTeX setup](study/README.md#从空目录复算). The first run downloads public inputs. Choose a fresh output folder.

```shell
python -X utf8 tools/workflow.py thesis local/paper
```

Open `local/paper/main.pdf`. This command reruns the published experiment and compiles the supplied chapters. For a different research question, [configure your own study](docs/project.md).

## How to write up one extra correct item

On 12 synthetic parts, Rule A scores 8/12 and Rule B scores 9/12 (+8.33 pp). Aligning predictions by part ID reveals that Rule B fixed 3 errors while breaking 2 previously correct items.

![Synthetic paired comparison: switching from Rule A to Rule B fixes 3 items and breaks 2 items.](examples/report/figure.svg)

Follow the [worked example](examples/README.md) or open the [sample report](examples/report/report.md) to trace raw readings, paired CSVs, figure generation and review responses. Run it offline with Python 3.10+ stdlib only:

```shell
python tools/workflow.py demo local/demo
python tools/workflow.py verify local/demo
```

## Start your own study

From proposal to defense, the repository ships **9 guides, 11 worksheets and 27 prompt sets** (in Chinese) plus a [writing standard](docs/writing-standard.md) and [31-point checklist](docs/writing-checklist.md). Run `python -X utf8 tools/workflow.py brief` to list all 14 task types without reading your manuscript.

| Stage | Guide | Worksheet | Prompts |
| --- | --- | --- | --- |
| Project setup & human/AI split | [Workflow overview](docs/00-workflow.md) | [Collaboration](templates/collaboration.md) | [All prompts](prompts/) |
| Topic, proposal & literature | [Planning](docs/01-planning.md) | [Plan](templates/plan.md) · [Literature](templates/literature.md) | [Planning](prompts/planning.md) |
| Experiments & full runs | [Experiments](docs/02-experiments.md) | [Experiment log](templates/experiment.md) | [Experiments](prompts/experiments.md) |
| Figures, diagrams & print check | [Figures](docs/03-figures.md) | [Figure log](templates/figure.md) | [Figures](prompts/figures.md) |
| Section planning & minimal edits | [Writing](docs/04-writing.md) | [Section sheet](templates/section.md) | [Writing](prompts/writing.md) |
| Claim audit & independent review | [Review](docs/05-review.md) | [Review sheet](templates/review.md) | [Review](prompts/review.md) |
| Compilation, submission & defense | [Delivery](docs/06-delivery.md) | [Delivery checklist](templates/delivery.md) | [Defense prep](prompts/review.md) |
| Cross-session handoff | [Handoff](docs/07-handoff.md) | [Task](templates/handoff.md) · [Figure](templates/figure-handoff.md) · [Decisions](templates/revision-decisions.md) | [Handoff](prompts/handoff.md) |
| Tool & skill catalog by stage | [Tools by stage](docs/08-tools.md) | [Synthetic test](docs/tools-experiments.md) | [Skill usage](docs/tools-skills.md) |

<details>
<summary>Browse the original Chinese materials</summary>

[9 篇指南](docs/00-workflow.md) · [11 份工作表](templates/) · [27 组协作提示词](prompts/)

</details>

### Already have results or a draft?

- **Paired predictions** — run `compare` on two CSVs ([example](examples/README.md)) to reject duplicate/missing IDs and compute aligned accuracy.
- **Track which draft was revised** — use [snapshot.py](docs/snapshot.md) to hash manuscripts, figures, configs and PDFs before/after revision.
- **Audit PDF pages** — use [pdf_audit.py](docs/pdf-audit.md) (requires PyMuPDF) for text layers, image coverage, font sizes, placeholders and internal links.
- **Compare section length & wording** — use [paragraphs.py](docs/paragraphs.md) against a local paragraph index.
- **Audit editable slide figures** — use [pptx_audit.py](docs/pptx-audit.md) and the [figure handoff guide](docs/figure-handoff.md).
- **Verify side-by-side PDF annotations** — use [annotation_check.py](docs/annotation-check.md) (requires PyMuPDF).

## Scope and contributing

This repository publishes research methods, teaching materials and two independent AI-assisted studies. Personal manuscripts, private datasets, raw corpora, model weights and university templates are excluded. Follow your own institution's rules on formatting, anonymity and AI disclosure. Code and documentation are under the [MIT license](LICENSE); linked projects keep their own licenses. See [CONTRIBUTING.md](CONTRIBUTING.md).

---

[![Local-first](https://img.shields.io/badge/privacy-local--first-007f72?style=flat-square)](#scope-and-contributing) [![Python + XeLaTeX](https://img.shields.io/badge/stack-Python%203.10%2B%20%7C%20XeLaTeX-3265bc?style=flat-square)](#set-up-your-workspace) [![Release v1.0.0](https://img.shields.io/badge/release-v1.0.0-2b7a4b?style=flat-square)](https://github.com/wind127/thesis-workflow/releases/tag/v1.0.0) [![MIT](https://img.shields.io/badge/license-MIT-536579?style=flat-square)](LICENSE) [![CI](https://github.com/wind127/thesis-workflow/actions/workflows/vision-v1.yml/badge.svg?branch=main)](https://github.com/wind127/thesis-workflow/actions/workflows/vision-v1.yml)
