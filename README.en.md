# Thesis Workflow

[简体中文](README.md) · [Try the example](#try-a-project-without-downloading-a-model) · [Start your own study](#start-your-own-study) · [Optional Codex skill](skills/thesis-workflow/SKILL.md) · [MIT](LICENSE)

**A gap of just 0.26 percentage points in macro F1 hid 8,814 disagreements.** On long-tailed CIFAR-100, weighting and resampling produced similar average scores with ResNet-18. Matching predictions by test image and run told a different story. The same images appeared in five runs. See [PDF pages 46–47](editions/vision/thesis.pdf) and [the paired analysis](docs/long-form.md).

[![Revised image classification study with its cover, run-level comparisons and matched-budget controls.](editions/vision/preview.png)](editions/vision/thesis.pdf)

Follow a research question from the experiment plan through individual predictions, figures, review and a revised manuscript. Both demonstrations are 85-page Chinese research drafts with English abstracts, editable XeLaTeX sources and executable checks.

The table links to the **revised editions**. The rebuild guides and v1.0.0 checksums cover the original experiments and papers. [Compare both editions](editions/README.md), [inspect paired AI readings](evaluation/writing/reading.md) or [plan a section](docs/long-form.md). The new editions reuse the public measurements. These are learning materials and have no degree approval.

| Study | Revised papers | Original build | Inspect the evidence |
|---|---|---|---|
| Long-tailed image classification | [PDF](editions/vision/thesis.pdf) · [TeX](editions/vision/latex-source.zip) | [Guide](vision/README.md) | [480 runs](vision/showcase/metrics.csv) · [Independent review](evaluation/vision/README.md) |
| Few-shot intent classification | [PDF](editions/study/thesis.pdf) · [TeX](editions/study/latex-source.zip) | [Guide](study/README.md) | [400 runs](study/showcase/metrics.csv) · [Regression tests](evaluation/report.md) |

[Release 1.0.0](https://github.com/wind127/thesis-workflow/releases/tag/v1.0.0) · [Reproduction log](evaluation/vision/reproduction.md) · [SHA-256 checksums](SHA256SUMS) · [CI](https://github.com/wind127/thesis-workflow/actions/workflows/vision-v1.yml)

## Try a project without downloading a model

Python 3.10+ and Git are sufficient for the example. It estimates energy from a synthetic power curve and checks the computed report against an analytic integral.

~~~shell
git clone https://github.com/wind127/thesis-workflow.git
cd thesis-workflow
python -X utf8 tools/project.py examples/mini-study/project.json local/first
python -X utf8 tools/project.py examples/mini-study/project.json local/first --resume
~~~

Read each configuration and its Python stages before running them. The runner checks hashes for declared inputs and outputs on resume and executes the final audit again. It does not sandbox the scripts.

## Audit a published study offline

~~~shell
python -m pip install numpy==1.26.4 PyMuPDF==1.25.5
python -X utf8 vision/check.py vision/showcase
python -X utf8 evaluation/vision/replay.py
~~~

The first blind run detected 17 of 18 injected errors and accepted all five valid controls. The missed case removed a running header while leaving the abstract heading intact. The updated checks caught all 18 on replay. These are separate outcomes on the same fixed suite.

The visual study also exposed a limitation in the official split. Ten CIFAR-100 test rows matched training pixels and two pairs of test images carried conflicting labels. The main comparison retained its direction after removing all 14 rows. See the [independent method audit](evaluation/vision/method-review.md).

## Start your own study

Use `python -X utf8 tools/workflow.py init local/my-study` to get a new workspace. Follow the [project interface](docs/project.md) to supply the experiments, reporting code and checks appropriate to the research question. AI agents designed and wrote the studies during development. The commands regenerate results and typeset the supplied manuscripts. A new study requires its own research design, writing and critical review. Neither example has been evaluated for a degree.

New workspaces include a [Chinese thesis writing standard](docs/writing-standard.md) and a [31-point review checklist](docs/writing-checklist.md). Run `python -X utf8 tools/workflow.py brief` to list section types. The command prints writing, revision or review instructions without reading your manuscript.
