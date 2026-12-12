"""对一小时合成功率曲线分别做复合梯形和中点积分，单位 Wh。"""
import json
import math
from pathlib import Path
import sys

design = json.loads(Path(__file__).with_name("design.json").read_text("utf8"))
out = Path(sys.argv[1])


def power(t):
    return (design["base"] + design["amplitude"] * math.cos(math.tau * design["cycles"] * t)
            + design["quadratic"] * t * t)


rows = []
for n in design["panels"]:
    trap = math.fsum((power(i/n) + power((i+1)/n)) / 2 for i in range(n)) / n
    mid = math.fsum(power((i+.5)/n) for i in range(n)) / n
    rows.append({"n": n, "trapezoid": trap, "midpoint": mid})
(out / "estimates.json").write_text(json.dumps(rows, indent=2) + "\n", "utf8", newline="\n")
