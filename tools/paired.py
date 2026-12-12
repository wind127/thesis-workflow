"""逐条配对比较。输入输出为内存中的 UTF-8 字节，不依赖模型或训练环境。"""

import csv
import hashlib
import io
import json
from collections import Counter


def encode_json(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def read_rows(data, headers, name):
    stream = io.StringIO(data.decode("utf-8-sig"), newline="")
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != headers:
        raise ValueError(f"{name} 的表头应为 {','.join(headers)}")
    result = {}
    for row in rows:
        if len(row) != len(headers) or any(
            not v.strip() or v != v.strip() or not v.isprintable() for v in row
        ):
            raise ValueError(f"{name} 第 {rows.line_num} 行字段缺失、多余或含异常空白")
        if row[0] in result:
            raise ValueError(f"{name} 第 {rows.line_num} 行 ID 重复")
        result[row[0]] = row[1:]
    if not result:
        raise ValueError(f"{name} 没有记录")
    return result


def as_csv(rows):
    stream = io.StringIO(newline="")
    csv.writer(stream, lineterminator="\n").writerows(rows)
    return stream.getvalue().encode()


def demo_inputs(parts):
    """两个预先固定的规则。规则只接收读数，标签单独留作计分。"""
    values = read_rows(parts, ["id", "x", "y", "label"], "parts.csv")
    truth = [["id", "label"]]
    a = [["id", "prediction"]]
    b = [["id", "prediction"]]
    for key, (x, y, label) in values.items():
        x, y = int(x), int(y)
        truth.append([key, label])
        a.append([key, "合格" if x >= 5 else "不合格"])
        b.append([key, "合格" if x + y >= 10 else "不合格"])
    return {"truth.csv": as_csv(truth), "a.csv": as_csv(a), "b.csv": as_csv(b)}


def pair(inputs):
    truth = read_rows(inputs["truth.csv"], ["id", "label"], "truth.csv")
    left, right = [
        read_rows(inputs[name], ["id", "prediction"], name) for name in ("a.csv", "b.csv")
    ]
    for method, predictions in (("甲", left), ("乙", right)):
        missing = truth.keys() - predictions.keys()
        extra = predictions.keys() - truth.keys()
        if missing or extra:
            raise ValueError(f"方法{method}缺少 {len(missing)} 条，多出 {len(extra)} 条")
    group = {(True, True): "a", (True, False): "b", (False, True): "c", (False, False): "d"}
    pairs = [["id", "label", "A", "B", "group"]]
    counts = Counter(dict.fromkeys("abcd", 0))
    hits_a = hits_b = 0
    for key, (label,) in truth.items():
        a, b = left[key][0], right[key][0]
        tag = group[a == label, b == label]
        counts[tag] += 1
        hits_a += a == label
        hits_b += b == label
        pairs.append([key, label, a, b, tag])
    if hits_b - hits_a != counts["c"] - counts["b"]:
        raise ValueError("配对方向与计数不一致")
    stats = dict(n=len(truth), correct_A=hits_a, correct_B=hits_b, groups=dict(counts))
    return stats, as_csv(pairs)


def figure(stats, demo):
    """同尺度条形图。标签只使用计数，不将数据中的文本写入 SVG。"""
    c, b = stats["groups"]["c"], stats["groups"]["b"]
    scale = 420 / max(c, b, 1)
    title = "合成教学示例" if demo else "逐条配对比较"
    unit = "件" if demo else "条"
    bars = []
    for top, direction, value, color in [(96, "错转对", c, "#08766f"), (161, "对转错", b, "#ae4c23")]:
        width = scale * value
        bars.append(f'''<text x="42" y="{top+26}">{direction}</text>
  <rect x="151" y="{top}" width="{width:.3f}" height="36" fill="{color}"/>
  <text x="{167+width:.3f}" y="{top+26}" font-weight="bold">{value} {unit}</text>''')
    rows = "\n  ".join(bars)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 274" width="760" height="274"
     role="img" aria-labelledby="title desc">
  <title id="title">{title} · 从方法甲到方法乙</title>
  <desc id="desc">共 {stats['n']} {unit}，错转对 {c} {unit}，对转错 {b} {unit}。</desc>
  <rect width="760" height="274" fill="#fafaf7"/>
  <g font-family="Noto Sans CJK SC, Microsoft YaHei, PingFang SC, sans-serif" font-size="21" fill="#182d38">
  <text x="42" y="51" font-size="25" font-weight="bold">从方法甲到方法乙，哪些判定变了？</text>
  <text x="718" y="49" font-size="17" text-anchor="end" fill="#475969">{title}</text>
  <path d="M42 70H718 M151 84V209" stroke="#a6b4b5"/>
  {rows}
  <text x="42" y="246" font-size="17" fill="#475969">共 {stats['n']} {unit}，仅显示判定正误发生变化的记录。两组计数使用相同尺度。</text>
  </g>
</svg>
'''.encode()


def report(s, demo):
    n, a, b = s["n"], s["correct_A"], s["correct_B"]
    g = s["groups"]
    title = "E1 · 合成零件示例" if demo else "两种方法的配对比较"
    note = "这组手工构造的读数和标签仅供教学。" if demo else "请另核标签来源、划分和评价条件。"
    return f"""# {title}

{note} 以 [参考标签](truth.csv) 中的每个 ID 为单位，分别核对[甲](a.csv)和[乙](b.csv)的预测。准确率为判对数除以总数。

| 方法 | 判对数 | 总数 | 准确率 |
| --- | ---: | ---: | ---: |
| 甲 | {a} | {n} | {100*a/n:.2f}% |
| 乙 | {b} | {n} | {100*b/n:.2f}% |

准确率之差（乙减甲）为 {100*(b-a)/n:+.2f} 个百分点。差值由原始计数计算。

![从甲到乙，错转对 {g['c']} 条，对转错 {g['b']} 条](figure.svg)

[逐条核对](paired.csv)时，a 为都对（{g['a']}），b 为甲对乙错（{g['b']}），c 为甲错乙对（{g['c']}），d 为都错（{g['d']}）。图中只画正确性改变的记录。完整计数见 [counts.json](counts.json)。

这里只描述当前成员上的差异。因果归因、统计显著性及新来源的表现均需另外检验。
""".encode()


def build(inputs, parts=None):
    demo = parts is not None
    data = dict(inputs)
    if demo:
        if inputs != demo_inputs(parts):
            raise ValueError("合成读数与规则输出不一致")
        data["parts.csv"] = parts
    stats, data["paired.csv"] = pair(inputs)
    data["counts.json"] = encode_json(stats)
    data["figure.svg"] = figure(stats, demo)
    data["report.md"] = report(stats, demo)
    hashes = {name: hashlib.sha256(content).hexdigest() for name, content in data.items()}
    data["manifest.json"] = encode_json({"format": 1, "demo": demo, "sha256": hashes})
    return data
