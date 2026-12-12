# 怎样贡献

欢迎补充其他学科的真实工作方法。可以从一次失败、一次复核或一处容易误读的表格写起。用匿名合成材料重现问题，并说明怎样检查改法。提交的代码和文档采用本项目的 [MIT 许可](LICENSE)。

## 提问题或改指南

1. 给出流程中的位置、输入是什么、预期会发生什么、实际卡在哪里。若涉及程序，附平台、Python 版本、命令、退出码和删去私人信息的最小输入。
2. 区分自己实践过的办法与尚未试过的建议。新指南应说明适用范围、操作、产物、验收和常见误判。新增模板时，检查复制到独立目录后能否使用。
3. 涉及他人工作时核对引用与授权。不提交未公开的论文、评语原件、真实样本、密钥、聊天、私有链接、带身份信息的路径和未经许可的内容。请在提交前自行检查差异与历史。

## 本地检查

只改指南时，在仓库根目录用 Python 3.10 或更高版本运行以下命令即可。它们检查本地链接、发布件摘要、指南中的脚本和小型报告。

~~~shell
python -X utf8 -m unittest discover -s tests -p test_docs.py -v
python -X utf8 tools/workflow.py verify examples/report
git diff --check
~~~

提交前建议在独立的 Python 3.11 虚拟环境中按下列顺序复查。首次安装依赖需要联网。安装后，检查使用随仓库提供的预测、论文和合成输入，无须下载数据集、训练模型、调用 API 或安装 TeX。若已运行过小算例，请将前两条项目命令中的 `local/ci-demo` 同时改成新的目录名。

~~~shell
python -m pip install -r study/requirements.txt
python -X utf8 tools/project.py examples/mini-study/project.json local/ci-demo
python -X utf8 tools/project.py examples/mini-study/project.json local/ci-demo --resume
python -X utf8 tools/workflow.py verify examples/report
python -X utf8 -m unittest discover -s tests -v
python -X utf8 tools/evaluate.py release
python -X utf8 vision/check.py vision/showcase
python -X utf8 evaluation/vision/replay.py
git diff --check
~~~

缺少 NumPy、SciPy 或 PyMuPDF 等依赖时，部分单元测试会跳过。系统不支持的链接类型也会跳过，请核对日志中的原因。最后三项分别复核文本案例、视觉发布件与封存故障。重训方法另见[文本指南](study/README.md)和[视觉指南](vision/README.md)。

[持续集成](.github/workflows/vision-v1.yml)在 Windows 和 Linux 上检查主分支推送及拉取请求，也可手动运行。流程只读，不会更新标签或发布附件。

如果改了配对逻辑，补充手算案例，覆盖持平、反向和缺失。若报告格式或统计定义确需调整，先在**新目录**运行 `demo`，检查每个文件的差异，确认原始计数、图、表、说明和手算相符后再同步更新示例及相关测试。不要只改摘要清单来通过检查。

改动按可单独复核的任务分开提交。说明改动原因、已运行的命令、未覆盖情形和结果边界。
