"""用积分输出和解析值生成短报告。"""
import json
from pathlib import Path
import sys

out = Path(sys.argv[1])
rows = json.loads((out / "estimates.json").read_text("utf8"))
cfg = json.loads(Path(__file__).with_name("design.json").read_text("utf8"))
exact = cfg["base"] + cfg["quadratic"] / 3
lines = [
    "# 采样加密能否减小能耗估计误差？",
    "",
    f"设一小时内合成功率为 P(t) = {cfg['base']} + {cfg['amplitude']} cos(2π × "
    f"{cfg['cycles']}t) + {cfg['quadratic']}t² W，时间 t 以小时计。"
    f"解析积分为 {exact:.3f} Wh。下表列出估计值减去解析积分的有符号偏差。",
    "",
    "| 等长区间数 | 梯形偏差 (Wh) | 中点偏差 (Wh) |",
    "| ---: | ---: | ---: |",
]
for r in rows:
    lines.append(f"| {r['n']} | {r['trapezoid']-exact:+.6f} | {r['midpoint']-exact:+.6f} |")
aliased = [str(r["n"]) for r in rows if cfg["cycles"] % r["n"] == 0]
if aliased:
    lines.extend(["", f"当区间数为 {'、'.join(aliased)} 时，每一步跨过整数个周期。"
                  "同一种求积规则在各区间反复采到同一相位，周期项的贡献无法抵消。"])
lines += ["", "这个算例只讨论给定频率和起始相位下的数值积分，未测量真实设备。"]
(out / "report.md").write_text("\n".join(lines) + "\n", "utf8", newline="\n")
