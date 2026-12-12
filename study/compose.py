"""Review a draft against observations and write scoped claims."""
import csv
import hashlib
import json
import numpy as np
from corpus import CFG, HERE, save

DS = tuple(CFG["datasets"])


def export(rows, root):
    fields = ["dataset", "seed", "k", "method", "accuracy", "macro_f1", "beta"]
    metrics = ("nll", "brier", "confidence", "ece")
    with (root / "metrics.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(fields + [s+"_"+m for s in ("raw", "cal") for m in metrics])
        for r in rows:
            numbers = [r["raw"]["accuracy"], r["f1"], r["beta"]]
            numbers += [r[s][m] for s in ("raw", "cal") for m in metrics]
            writer.writerow([r[k] for k in fields[:4]] + [f"{v:.8f}" for v in numbers])


def paired_check(packs, scores, root):
    from paired import pair, as_csv
    results = {}
    for ds in DS:
        p = packs[ds]
        ids = [f"{s}-{idx}" for s in CFG["seeds"] for idx in p["test"]]
        def column(header, arr):
            return as_csv([["id", header], *zip(ids, arr.ravel().tolist(), strict=True)])
        counts, rows = pair({"truth.csv": column("label", np.tile(p["labels"], 10)),
                             "a.csv": column("prediction", p["pred"][:, 2, 1]),
                             "b.csv": column("prediction", p["pred"][:, 2, 3])})
        a = scores[ds]["4"]["R"]["paired"]
        if list(counts["groups"].values()) != [a[k] for k in ("tie_right","loss","gain","tie_wrong")]:
            raise ValueError("逐行计数与矩阵计算不符")
        (root / (ds+"-pairs.csv")).write_bytes(rows)
        results[ds] = counts
    save(root/"paired.json", results)
    return results


def evidence(scores, extra, cal, packs):
    """Reject stale narrative, including changes that leave mean accuracy unaltered."""
    out = {}
    for ds in DS:
        p = packs[ds]
        arrays = {k: hashlib.sha256(np.ascontiguousarray(v, dtype="<i8").tobytes()).hexdigest()
                  for k,v in p.items()}
        out[ds] = dict(arrays=arrays, paths=extra[ds]["contrasts"], excluded=extra[ds]["excluded"],
                       sweep=np.round(extra[ds]["lambda"], 2).tolist(),
                       primary=[round(scores[ds]["4"][m]["mean"], 2) for m in CFG["methods"]],
                       nll=[round(cal[ds]["4"][m]["cal"]["nll"], 3) for m in CFG["methods"]])
    return out


def review(root, scores, cal, packs, extra):
    first, revised, issues = [], [], []
    for ds in DS:
        z = scores[ds]["4"]
        d = z["R"]["paired"]
        first.append(f"{ds} 上 P 的准确率为 {z['P']['mean']:.2f}%，R 为 {z['R']['mean']:.2f}%。")
        if d["gain"] and d["loss"]:
            issues.append(f"{ds} 两种变化同时出现。初稿的均值隐藏了 {d['gain']} 次纠正和 {d['loss']} 次新增错误。")
        revised.append(f"{ds} 上，P 与 R 的十轮平均准确率分别为 {z['P']['mean']:.2f}\\% 和 "
                       f"{z['R']['mean']:.2f}\\%，R 减 P 为 \\({d['delta']:+.2f}\\) 个百分点，"
                       f"差值的样本标准差为 {d['sd']:.2f} 个百分点。"
                       f"逐轮差值在 \\({d['lo']:+.2f}\\) 至 \\({d['hi']:+.2f}\\) 个百分点之间。")
    draft = "".join(first)
    (root/"draft.txt").write_text(draft+"\n", encoding="utf8")
    counts = paired_check(packs, scores, root)
    if "轮" not in draft:
        issues.append("初稿未给出抽样单位。补十轮配对范围，固定测试记录重复计分。")
    if any(v["n"] != len(packs[k]["test"]) for k,v in counts.items()):
        issues.append("表中次数与测试行数分母不同。保留第 5 章逐行合并表，不把预测次数视为独立样本。")
    if any(len(packs[k]["dev"]) for k in DS):
        issues.append("概率估计另用了校准标签。摘要分别列分类与校准预算，标明原始分数的单位刻度。")
    current = evidence(scores, extra, cal, packs)
    save(root/"evidence.json", current)
    expected = json.loads((HERE/"reference.json").read_text(encoding="utf8"))
    if current != expected:
        raise ValueError("复算偏离已审阅的示范，已保存 evidence.json。请比较版本、划分、预测和指标，重新评阅文稿。")
    a, b = (counts[k]["groups"] for k in DS)
    if all(scores[k]["4"]["R"]["paired"]["hi"] < 0 for k in DS):
        revised.append(f"两组实验中 R 的准确率逐轮均低于 P。不过，R 也纠正了 P 在两组语料上的 {a['c']} 和 {b['c']} 次错误。"
                       f"这两项计数来自相同测试行在十轮支持集上的重复预测，后文进一步分析哪些请求从中获益。")
    final = "".join(revised)
    (root/"gen"/"paired-note.tex").write_text(final+"\n", encoding="utf8")
    report = ["# 主比较的自动审阅", "", "## 保留的初稿", "", draft, "",
              "## 检查依据及修订", "", *["- "+s for s in issues], "",
              "## 写入第五章的段落", "", final.replace('\\%', '%').replace('\\(','').replace('\\)',''), "",
              "## 复算范围", "",
              "对齐抽样种子与测试行号，以仓库逐行 CSV 工具复算 P、R 的四格计数，并核对矩阵结果。"
              "再比对划分、逐条预测摘要、主结果与附录对照。检查通过只说明这些条件成立，"
              "文献解释、外部效度和写作水平仍须独立评阅。"]
    (root/"review.md").write_text("\n".join(report)+"\n", encoding="utf8")


def cover(scores, gen):
    lines = [r"\fill[pale] (29,131) rectangle (181,204);"]
    for ds, x in zip(DS, (46,119)):
        lines.append(rf"\node[anchor=west,inner sep=0pt,text=ink,font=\sffamily\bfseries] at ({x},140) {{{ds}}};")
        for val in [50,70,90]:
            y = 186-(val-50)*.87
            lines.extend([rf"\draw[ink!19] ({x},{y}) -- ({x+52},{y});",
                          rf"\node[anchor=east,text=ink,font=\sffamily\footnotesize] at ({x-1},{y}) {{{val}}};"])
        for m,col in (("P","sea"),("R","rust")):
            coords = []
            for i,k in enumerate(CFG["shots"]):
                a, b = x+13*i, 186-(scores[ds][str(k)][m]["mean"]-50)*.87
                coords.append(f"({a},{b:.3f})")
                if m=="P":
                    lines.append(rf"\node[text=ink,font=\sffamily\footnotesize] at ({a},191) {{{k}}};")
            style = "solid" if m=="P" else "dashed"
            lines.append(rf"\draw[{col},{style},line width=.9pt] "+" -- ".join(coords)+";")
            lines.extend(rf"\fill[{col}] {xy} circle (.60mm);" for xy in coords)
    lines.append(r"\node[text=ink,font=\small] at (105,199) {每类支持样本数与准确率（\%）\qquad \textcolor{sea}{实线\quad 单位原型}\qquad \textcolor{rust}{虚线\quad 岭回归}};")
    (gen/"cover.tex").write_text("\n".join(lines)+"\n", encoding="utf8")


def abstract(scores, cal, gen):
    (p,q),(r,s) = [[scores[ds]["4"][m]["mean"] for ds in DS] for m in ("P","R")]
    (a,b),(c,d) = [[cal[ds]["4"]["P"][mode]["nll"] for ds in DS] for mode in ("raw","cal")]
    i,j = [sum(v>0 for v in scores[ds]["4"]["R"]["by_label"]) for ds in DS]
    text = rf"""
\chapter*{{摘\quad 要}}
\markboth{{摘要}}{{}}
\addcontentsline{{toc}}{{chapter}}{{摘要}}
面向新意图构建文本分类器时，每类常常只有少量标注例句。在冻结预训练语言模型的条件下，可以直接用每个意图的平均表示进行分类，也可以利用所有例句联合学习决策边界。两种做法依赖同一组文本表示，却可能给出不同的类别和置信度。本文研究读出方式对分类结果的影响，以及标注有限时如何评价预测的可靠性。

（1）在 CLINC150 和 BANKING77 两组英文语料上构建配对实验。每类取 1、2、4、8、16 条支持样本，按十个种子重复抽样。在词项原型之外，固定同一个句子编码器，比较单位原型、中心化原型和岭回归。每类四例时，单位原型在两个测试集上的平均准确率分别为 {p:.2f}\% 和 {q:.2f}\%，岭回归分别为 {r:.2f}\% 和 {s:.2f}\%。中心化的平均收益主要出现在每类一例的条件下。

（2）逐条追踪预测由对到错、由错到对以及错误去向的变化。四例条件下，岭回归在两个数据集各十轮的总体准确率均低于单位原型，但分别有 {i} 和 {j} 个意图的平均召回率上升。对照权向量归一化和正则强度发现，当各类向量和非零且最高分唯一时，惩罚增大会使岭回归的预测趋近直接按类向量和计分的结果，权向量归一化后则趋近单位原型的预测。

（3）每类另取十条校准记录，保持预测类别不变，以独立标注确定分数的温度。每类四例时，相对于将原始分数直接送入单位温度的 softmax，单位原型的平均负对数似然分别从 {a:.3f} 和 {b:.3f} 降至 {c:.3f} 和 {d:.3f}。分箱校准误差与对数损失对同一组模型的排序有时不同。结论限于所测编码器、已知意图和固定测试集，校准效果还取决于额外标注。

\noindent\textbf{{关键词}}\quad 少样本文本分类；预训练语言模型；意图识别；类别原型；置信度校准
\chapter*{{Abstract}}
\markboth{{Abstract}}{{}}
\addcontentsline{{toc}}{{chapter}}{{Abstract}}
With only a few labeled examples per intent, a classifier can compare an utterance with class prototypes or learn decision boundaries jointly. Both approaches can use the same frozen sentence encoder while assigning different labels and confidence scores. This study examines how the readout affects intent classification and how much supervision is used to interpret its scores.

On CLINC150 and BANKING77, we sample nested support sets of 1, 2, 4, 8 and 16 examples per class across ten draws. We compare a lexical baseline and three readouts of the same pretrained encoder. With four examples per class, unit prototypes achieve mean accuracies of {p:.2f}\% and {q:.2f}\%, compared with {r:.2f}\% and {s:.2f}\% for ridge regression. Centering helps most at one example per class.

We track corrections, regressions and changes between two incorrect labels. At four shots, ridge regression has lower overall accuracy in every paired draw but improves mean recall for {i} and {j} intents, respectively. Under strong regularization its predictions approach those of unnormalized class sums. Normalizing the weight vectors changes this limit to unit prototypes for queries with a unique maximizer and nonzero class sums.

We fit a scalar temperature using ten additional labeled examples per class. At four shots, mean negative log likelihood for unit prototypes falls from {a:.3f} and {b:.3f} under a unit-scale softmax to {c:.3f} and {d:.3f}, respectively, with no change in predicted labels. Binned calibration error and log loss sometimes rank models differently. These findings concern a single encoder, known intents and fixed test sets. Calibration requires a separate labeling budget.

\noindent\textbf{{Keywords}}\quad few-shot text classification, pretrained language models, intent classification, class prototypes, confidence calibration
"""
    (gen/"abstract.tex").write_text(text.strip()+"\n", encoding="utf8")
