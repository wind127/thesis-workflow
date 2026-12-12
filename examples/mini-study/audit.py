"""用解析误差公式复核估计值及报告表格，不调用积分实现。"""
import json
from math import isclose
from pathlib import Path
import sys

out = Path(sys.argv[1])
cfg = json.loads(Path(__file__).with_name("design.json").read_text("utf8"))
rows = json.loads((out / "estimates.json").read_text("utf8"))
table = (out / "report.md").read_text("utf8").splitlines()
q = cfg["quadratic"]
true = cfg["base"] + q/3
if cfg["cycles"] <= 0 or [r["n"] for r in rows] != cfg["panels"] or not rows:
    sys.exit("采样设置不符")
for row in rows:
    n = row["n"]
    cycles, rem = divmod(cfg["cycles"], n)
    alias = 0 if rem else cfg["amplitude"]
    trap_error = alias + q/(6*n*n)
    mid_error = (-1)**cycles * alias - q/(12*n*n)
    for key, error in (("trapezoid", trap_error), ("midpoint", mid_error)):
        if not isclose(row[key], true + error, rel_tol=0, abs_tol=1e-9):
            sys.exit(f"解析核对失败，{key} 的区间数为 {n}")
    if table.count(f"| {n} | {trap_error:+.6f} | {mid_error:+.6f} |") != 1:
        sys.exit(f"表格核对失败，区间数为 {n}")
print(f"已核对 {len(rows) * 2} 次积分及对应的报告偏差")
