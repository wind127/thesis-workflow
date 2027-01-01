# 把自己的研究接入工作流

每个研究项目用一份 JSON 指明要跑的 Python 脚本、它们读取的原始材料和应交付的文件。每个脚本只有一个位置参数，即本次运行的输出目录。例如，视觉研究以模型预测为中间产物，下面的数值计算研究以两种求积方法的估计值为中间产物。两者共用[同一个入口](../tools/project.py)。

## 用解析解检查一个研究结果

Python 3.10 以上即可。先阅读[算例配置](../examples/mini-study/project.json)和对应脚本。在仓库根目录运行，无须联网或安装依赖。

~~~shell
python -X utf8 tools/project.py examples/mini-study/project.json local/power-01
python -X utf8 tools/project.py examples/mini-study/project.json local/power-01 --resume
~~~

第一次运行在新目录生成估计值、报告及记录。第二次核验已有文件，跳过两项已完成的计算和写作任务，重新执行末尾的独立检查。若已用过这个目录，另选一个新名称发起新实验。

研究问题是增加采样点能否减小一小时能耗的估计偏差。算例给定合成功率曲线，周期项每小时振荡 24 次。恒定项与二次项的积分合计 104 Wh，周期项在一小时内积分为零。每个区间的端点参与梯形积分，中心参与中点积分。

| 文件 | 可检查的内容 |
| --- | --- |
| [design.json](../examples/mini-study/design.json) | 四组等分区间数、功率系数及频率。周期数取正整数 |
| [integrate.py](../examples/mini-study/integrate.py) | 实际计算 8 个积分近似值，保存为 `estimates.json` |
| [report.py](../examples/mini-study/report.py) | 计算有符号偏差，输出带单位和解释的 `report.md` |
| [audit.py](../examples/mini-study/audit.py) | 根据周期和二次项的解析误差独立检查每个值及报告对应行 |

打开 `local/power-01/report.md`。区间数从 12 增至 24，中点法偏差由 +29.993056 Wh 变成 −30.001736 Wh，绝对偏差略增。这两次每一步都跨越整数个周期，采样反复落到相同相位。继续增至 48，偏差降至 −0.000434 Wh。这个结论只适用于所设信号，不能当作仪器的实测精度。

## 换成另一项研究

项目配置和脚本放在仓库内。输入可以在本地忽略目录中，配置里不要放凭据。下例把试验、整理和检查分开。运行前要自己提供三个脚本和输入材料。

~~~json
{
  "version": 1,
  "stages": [
    {
      "name": "measure",
      "script": "case/measure.py",
      "inputs": ["case/settings.json", "local/input/readings.csv"],
      "outputs": ["measurements.json"]
    },
    {
      "name": "write",
      "script": "case/write.py",
      "inputs": ["case/chapters/*.md"],
      "outputs": ["paper.md", "figure.svg"]
    },
    {
      "name": "check",
      "script": "case/check.py",
      "outputs": []
    }
  ]
}
~~~

保存为 `case/project.json` 后，运行 `python -X utf8 tools/project.py case/project.json local/case-01`。按下列约定编写阶段脚本。

- 名称以英文字母起始，可加数字、下划线或连字符，且不能重复。脚本、输入、缓存路径相对仓库根目录，使用正斜杠。输入支持指定目录下的单层通配，如 `case/chapters/*.md`。请列全影响结果的模块、模板、参数和数据。入口不推断 import 关系。
- 入口以当前 Python 解释器从仓库根目录按序直接调用各脚本，传入绝对输出目录。脚本从 `Path(sys.argv[1])` 读取上游文件，在同一目录中生成自己的产物。配置的 `outputs` 均相对于这次输出目录。上游文件保持只读，所有阶段不得重复声明同一路径。
- 脚本退出码为零且产物存在时才记录阶段完成。只有最后一个阶段可以使用空输出列表。此类检查每次续跑都会执行，发现错误应以非零码退出。可独立重算指标、复核样本划分或检查图表与原始数据是否一致。
- [视觉项目配置](../vision/project.json)展示了缓存用法。可选的 `cache` 指定目录 `dir` 和清单 `manifest`。清单把文件名映射到包含来源 URL 与 SHA-256 的二元数组。入口预先检查已有文件，缺失的文件由阶段脚本取得，阶段结束和续跑时须全部匹配。衍生缓存由使用它的脚本负责校验。

## 中断、修改与复核

每个阶段成功后，工具原子更新输出目录中的 `.project.json`。它记录 Python 版本、工具和配置摘要、阶段耗时、声明的输入与输出及其 SHA-256。检查点只覆盖声明的文件。需要锁定 Python 包、驱动、外部排版工具等环境的项目，仍应保存依赖版本和运行环境，并在环境变化后另开目录。

每个阶段退出时，入口会复核之前各阶段的输入、缓存和产物。例如，整理脚本改动了测量阶段使用的参数文件，本次整理就不会被记录为完成，也不会继续运行后面的检查。使用 `--resume` 时，已完成阶段的文件、缓存或配置不一致也会中止运行。恢复原材料后可再核验。若改动属于新实验，请使用新目录保留两轮记录。入口脚本升级后，旧检查点也需用原版本续跑，或在新目录重跑。

每个输出目录同一时间只允许一个入口进程运行。请保留目录中的 `.project.lock`，进程退出后系统会释放锁，留下该文件是正常现象。若中途退出，请先确认阶段脚本已停止，再用 `--resume` 继续。失败阶段会从头执行，脚本应妥善处理上次留下的临时文件。入口保留了 `.project.json` 和 `.project.lock` 这两个文件名。

**请只运行已审阅的可信项目。** 配置会执行本机 Python 代码，阶段脚本具有当前用户的权限。入口不用 shell，拒绝链接路径和越出仓库的脚本。它不提供脚本隔离、外部签名或学术质量认证。内容哈希有助于发现非预期修改，无法识别清单生成前就存在的统计与论证错误。
