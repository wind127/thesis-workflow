"""Bounded scalar temperature fitting and held-out multiclass calibration.

Logits are the original scores, not probabilities. Fit only on the designated
calibration rows. Each call keeps just one task's score matrices in memory.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

BETA_MIN = 0.01
BETA_MAX = 200.0
BINS = 15
BUDGETS = (1, 2, 5, 10)
METHODS = ("W", "P", "C", "R")


def _check(condition, reason):
    if not condition:
        raise ValueError(reason)


def _inputs(scores, y):
    z = np.asarray(scores, dtype=np.float64)
    y = np.asarray(y)
    _check(z.ndim == 2 and z.shape[1] > 1 and np.isfinite(z).all(),
           "expected a finite matrix of class scores")
    _check(y.shape == (len(z),) and y.size and np.issubdtype(y.dtype, np.integer)
           and y.min() >= 0 and y.max() < z.shape[1], "invalid class indices")
    return z - z.max(axis=1, keepdims=True), y


def _fit(z, y):
    """Solve the derivative equation with boundary and unidentifiable cases."""
    # z is row-shifted. For exactly flat scores the NLL is constant in beta.
    if not np.any(z):
        return 1.0
    observed = float(z[np.arange(len(y)), y].mean())

    def gradient(b):
        weights = np.exp(z * b)
        score = np.einsum("ij,ij->i", weights, z) / weights.sum(axis=1)
        return float(score.mean()) - observed

    if gradient(BETA_MIN) >= 0:
        return BETA_MIN
    if gradient(BETA_MAX) <= 0:
        return BETA_MAX
    return float(brentq(gradient, BETA_MIN, BETA_MAX, xtol=1e-10, rtol=1e-12))


def fit_beta(scores, y):
    """Return the inverse temperature. Test labels are never supplied."""
    return _fit(*_inputs(scores, y))


def _bins(conf, correct, count):
    # [0,1/M), ... , [(M-1)/M,1]. Finite precision may produce exactly 1.
    idx = np.minimum((count * conf).astype(np.int64), count - 1)
    sizes = np.bincount(idx, minlength=count)
    mass = np.bincount(idx, weights=conf, minlength=count)
    hits = np.bincount(idx, weights=correct, minlength=count).astype(np.int64)
    return sizes, mass, hits


def _evaluate(z, y, beta, details=False):
    labels = np.argmax(z, axis=1)
    correct = labels == y
    rows = np.arange(len(y))
    w = np.exp(z * beta)
    total = w.sum(axis=1)
    nll = np.log(total) - beta * z[rows, y]
    w /= total[:, None]
    _check(np.array_equal(np.argmax(w, axis=1), labels),
           "probability argmax differs from the unscaled prediction")
    prob_y = w[rows, y]
    conf = w[rows, labels]
    brier = 1.0 + np.einsum("ij,ij->i", w, w) - 2 * prob_y
    sizes, mass, hits = _bins(conf, correct, BINS)
    gap = (mass - hits) / len(y)
    stat = {
        "beta": float(beta), "nll": float(nll.mean()), "brier": float(brier.mean()),
        "accuracy": float(correct.mean()), "confidence": float(conf.mean()),
        "ece": float(abs(gap).sum()), "over": float(np.maximum(gap, 0).sum()),
        "under": float(np.maximum(-gap, 0).sum()),
    }
    if details:
        stat["bins"] = {"size": sizes.tolist(), "mass": mass.tolist(), "hits": hits.tolist()}
        stat["by_bins"] = {}
        for count in (5, 10, 15, 30):
            _, expected, observed = _bins(conf, correct, count)
            stat["by_bins"][str(count)] = float(abs(expected - observed).sum() / len(y))
        stat["high"] = {str(q): {"total": int((conf >= q).sum()),
                                 "wrong": int(((conf >= q) & ~correct).sum())}
                        for q in (.9, .99)}
        err = ~correct
        stat["wrong_nll"] = float(nll[err].sum() / len(y))
        stat["right_nll"] = float(nll[correct].sum() / len(y))
        stat["flat"] = int(np.all(z == 0, axis=1).sum())
        stat["top_tie"] = int(((z == 0).sum(axis=1) > 1).sum())
    _check(abs(stat["confidence"] - stat["accuracy"] - stat["over"] + stat["under"])
           < 1e-10, "bin totals do not match the signed gap")
    return stat


def measure(scores, y, beta=1.0):
    """NLL in nats, unnormalised multiclass Brier score, top-label ECE."""
    _check(np.isfinite(beta) and beta > 0, "expected a positive beta")
    return _evaluate(*_inputs(scores, y), beta, details=True)


def _calibration_loss(z, y, beta):
    return float(np.log(np.exp(z * beta).sum(axis=1)).mean()
                 - beta * z[np.arange(len(y)), y].mean())


def evaluate(dataset, seed, k, method, dev_scores, dev_y, test_scores, test_y):
    """Fit on the separate balanced calibration set, then evaluate a single run."""
    z, labels = _inputs(dev_scores, dev_y)
    _check(np.all(np.bincount(labels, minlength=z.shape[1]) == 10),
           "expected ten calibration examples per class")
    _check(z.shape[1] == test_scores.shape[1], "class count mismatch")
    beta = _fit(z, labels)
    before = _calibration_loss(z, labels, 1.0)
    after = _calibration_loss(z, labels, beta)
    _check(after <= before + 1e-9, "calibration loss increased")
    test, y = _inputs(test_scores, test_y)
    detailed = k == 4
    result = {
        "dataset": str(dataset), "seed": int(seed), "k": int(k), "method": str(method),
        "beta": beta, "dev_nll_raw": before, "dev_nll_cal": after,
        "raw": _evaluate(test, y, 1.0, detailed),
        "cal": _evaluate(test, y, beta, detailed),
    }
    if detailed:
        small = result["budget"] = {}
        ids = np.argsort(labels, kind="stable").reshape(-1, 10)
        for n in BUDGETS[:-1]:
            # Stable class sort preserves the pre-assigned within-class order.
            take = ids[:, :n].ravel()
            b = _fit(z[take], labels[take])
            small[str(n)] = _evaluate(test, y, b)
    return result


DATASETS = ("CLINC150", "BANKING77")
SHOTS = (1, 2, 4, 8, 16)
KEYS = ("nll", "brier", "accuracy", "confidence", "ece", "over", "under", "beta")
COLORS = ("#69768A", "#007B72", "#B14F2E", "#58468D")


def _mean(values):
    return float(np.mean(list(values)))


def _average(metrics):
    return {key: _mean(x[key] for x in metrics) for key in KEYS}


def _summarize(group):
    """Reduce metrics over runs; pooled bin counts are for plotting only."""
    result = {}
    for phase in ("raw", "cal"):
        ms = [r[phase] for r in group]
        result[phase] = _average(ms)
        result[phase + "_sd"] = {
            key: float(np.std([x[key] for x in ms], ddof=1)) for key in KEYS
        }
        result["dev_nll_" + phase] = _mean(x["dev_nll_" + phase] for x in group)
    result["beta"] = result["cal"]["beta"]
    result["beta_at_bound"] = sum(r["beta"] in (BETA_MIN, BETA_MAX) for r in group)
    result["improved"] = {
        k: sum(r["cal"][k] < r["raw"][k] for r in group) for k in ("nll", "brier", "ece")
    }
    _check(all(r["raw"]["accuracy"] == r["cal"]["accuracy"] for r in group),
           "positive scaling must preserve the predicted class")
    if group[0]["k"] != 4:
        return result
    result["budget"] = {}
    for n in BUDGETS:
        ms = [r["budget"][str(n)] if n < 10 else r["cal"] for r in group]
        result["budget"][str(n)] = {
            **_average(ms), "lower_than_full": sum(
                m["nll"] < r["cal"]["nll"] for r, m in zip(group, ms)),
            "sd_beta": float(np.std([x["beta"] for x in ms], ddof=1)),
        }
    full = [r["cal"] for r in group]
    result["bins"] = {
        key: np.sum([x["bins"][key] for x in full], axis=0).tolist()
        for key in ("size", "mass", "hits")
    }
    result["by_bins"] = {
        key: _mean(x["by_bins"][key] for x in full) for key in full[0]["by_bins"]
    }
    result["high"] = {
        q: {k: _mean(x["high"][q][k] for x in full) for k in ("total", "wrong")}
        for q in ("0.9", "0.99")
    }
    for k in ("flat", "top_tie", "wrong_nll", "right_nll"):
        result[k] = _mean(x[k] for x in full)
    # Bin-wise pooling can cancel opposite calibration gaps across draws.
    shares = np.asarray(result["bins"]["size"], float)
    mass = np.asarray(result["bins"]["mass"])
    hits = np.asarray(result["bins"]["hits"])
    result["pooled_ece"] = float(np.abs(mass - hits).sum() / shares.sum())
    _check(result["pooled_ece"] <= result["cal"]["ece"] + 1e-10,
           "absolute calibration error cannot increase under pooling")
    return result


def summarize(rows):
    data = {}
    for row in rows:
        key = (row["dataset"], int(row["k"]), row["method"], int(row["seed"]))
        _check(key not in data, "duplicate run")
        data[key] = row
    summary = {}
    for name in DATASETS:
        summary[name] = {}
        for k in SHOTS:
            summary[name][str(k)] = {}
            aligned = {}
            for method in METHODS:
                group = [data.pop((name, k, method, seed)) for seed in range(127, 137)]
                summary[name][str(k)][method] = _summarize(group)
                aligned[method] = group
            if k == 4:
                comparison = summary[name]["4"]["R"]["paired_with_P"] = {}
                for metric in ("nll", "brier", "ece", "confidence"):
                    diff = np.array([r["cal"][metric] - p["cal"][metric]
                                     for r, p in zip(aligned["R"], aligned["P"])])
                    comparison[metric] = {
                        "mean": float(diff.mean()), "sd": float(diff.std(ddof=1)),
                        "min": float(diff.min()), "max": float(diff.max()),
                        "positive": int((diff > 0).sum()), "negative": int((diff < 0).sum()),
                    }
    _check(not data, "unexpected run")
    return summary


def _pct(x):
    return f"{100 * x:.2f}"


def _tab(gen, name, header, rows, spacing):
    def line(xs):
        _check(len(xs) == len(header), "table width")
        return " & ".join(str(x) for x in xs) + r" \\"

    fmt = "cc" + "r" * (len(header) - 2)
    lines = [r"\begingroup\small", rf"\setlength{{\tabcolsep}}{{{spacing}pt}}",
             r"\renewcommand{\arraystretch}{1.13}",
             rf"\begin{{tabular}}{{@{{}}{fmt}@{{}}}}\toprule",
             line(header), r"\midrule"]
    for i, row in enumerate(rows):
        if i == len(rows) // 2:
            lines.append(r"\midrule")
        lines.append(line(row))
    lines += [r"\bottomrule\end{tabular}\endgroup", ""]
    (gen / f"cal-{name}.tex").write_text("\n".join(lines), encoding="utf8", newline="\n")


def _tables(result, gen):
    main, confidence, bins, budgets, loss, paired = [], [], [], [], [], []
    contrasts = []
    for ds, lab in zip(DATASETS, ("CL", "BA")):
        for name in METHODS:
            r = result[ds]["4"][name]
            a, b = r["raw"], r["cal"]
            main.append([lab, name, _pct(b["accuracy"]), f'{b["beta"]:.2f}',
                         f'{a["nll"]:.3f}', f'{b["nll"]:.3f}',
                         f'{a["brier"]:.3f}', f'{b["brier"]:.3f}'])
            confidence.append([lab, name, _pct(a["confidence"]), _pct(b["confidence"]),
                               _pct(b["accuracy"]), _pct(a["ece"]), _pct(b["ece"]),
                               _pct(b["over"]), _pct(b["under"])])
            bins.append([lab, name, *[_pct(r["by_bins"][str(n)]) for n in (5, 10, 15, 30)],
                         _pct(r["pooled_ece"]), f'{r["top_tie"]:.1f}'])
            budgets.append([lab, name, *[f'{r["budget"][str(i)]["nll"]:.3f}' for i in BUDGETS],
                            *[_pct(r["budget"][str(i)]["ece"]) for i in BUDGETS]])
            loss.append([lab, name, f'{r["right_nll"]:.3f}', f'{r["wrong_nll"]:.3f}',
                         *[f'{r["high"][q][key]:.1f}' for q in ("0.9", "0.99")
                           for key in ("total", "wrong")]])
        for metric, label, scale in (("nll", "NLL", 1), ("brier", "Brier", 1),
                                     ("ece", "ECE", 100), ("confidence", "置信度", 100)):
            r = result[ds]["4"]["R"]["paired_with_P"][metric]
            contrasts.append([lab, label, *[f"{scale*r[v]:.3f}" for v in ("mean", "sd", "min", "max")],
                              r["positive"], r["negative"]])
        for k in SHOTS:
            p, q = (result[ds][str(k)][m]["cal"] for m in ("P", "R"))
            paired.append([lab, k, _pct(p["accuracy"]), _pct(q["accuracy"]),
                           f'{p["nll"]:.3f}', f'{q["nll"]:.3f}',
                           _pct(p["ece"]), _pct(q["ece"])])
    _tab(gen, "main", ["集", "法", "准确率", r"$\beta$", "NLL 前", "NLL 后",
                       "Brier 前", "Brier 后"], main, 5.9)
    _tab(gen, "confidence", ["集", "法", "置信前", "置信后", "准确率", "ECE 前",
                             "ECE 后", "过高", "过低"], confidence, 4.4)
    _tab(gen, "bins", ["集", "法", "5 箱", "10 箱", "15 箱", "30 箱", "跨轮合并", "并列数"],
         bins, 5.9)
    _tab(gen, "budget", ["集", "法", *[rf"$\ell_{{{n}}}$" for n in BUDGETS],
                         *[rf"$E_{{{n}}}$" for n in BUDGETS]], budgets, 4.9)
    _tab(gen, "loss", ["集", "法", "正确项", "错误项", r"$N_{90}$", r"$B_{90}$",
                       r"$N_{99}$", r"$B_{99}$"], loss, 5.8)
    _tab(gen, "shots", ["集", r"$k$", "P 准确率", "R 准确率", "P 损失", "R 损失",
                        "P ECE", "R ECE"], paired, 5.0)
    _tab(gen, "paired", ["集", "指标", "均值", "标准差", "最小", "最大", "正差", "负差"],
         contrasts, 5.7)


def _plot_axes(ax):
    ax.grid(lw=.6, color="#DEE5EB")
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#99A5B2")
    ax.tick_params(length=2.5, color="#99A5B2", pad=3)


def _canvas():
    from matplotlib.figure import Figure

    fig = Figure(figsize=(5.87, 3.05))
    axs = fig.subplots(1, 2, sharey=True)
    fig.subplots_adjust(left=.102, bottom=.18, right=.972, top=.78, wspace=.11)
    for ax, ds in zip(axs, DATASETS):
        _plot_axes(ax)
        ax.set_title(ds)
    return fig, axs


def _save(fig, axs, gen, key):
    fig.legend(*axs[0].get_legend_handles_labels(), ncols=4, frameon=False,
               columnspacing=1.3, loc="upper center")
    fig.savefig(gen / f"cal-{key}.pdf", metadata={"CreationDate": None, "ModDate": None})


def _plots(result, gen):
    styles = list(zip(METHODS, COLORS, ("s", "o", "^", "D"), ("--", "-", ":", "-.")))
    fig, axes = _canvas()
    for ax, ds in zip(axes, DATASETS):
        ax.plot([0, 1], [0, 1], ls=(0, (3, 3)), color="#939DA9", lw=.9)
        for m, col, shape, ls in styles:
            b = result[ds]["4"][m]["bins"]
            count, mass, hits = [np.asarray(b[key]) for key in ("size", "mass", "hits")]
            keep = count >= .005 * count.sum()
            ax.plot(mass[keep] / count[keep], hits[keep] / count[keep],
                    label=m, color=col, marker=shape, ms=4., lw=.95, ls=ls, mfc="white")
        ax.set(xlim=(-.025, 1.025), ylim=(-.025, 1.025), xlabel="Mean confidence",
               xticks=np.arange(0, 1.01, .2))
    axes[0].set_ylabel("Accuracy in bin")
    _save(fig, axes, gen, "reliability")
    fig, axes = _canvas()
    for ax, ds in zip(axes, DATASETS):
        for m, col, shape, ls in styles:
            values = [result[ds][str(k)][m]["cal"]["nll"] for k in SHOTS]
            ax.plot(range(len(SHOTS)), values, label=m, color=col, marker=shape,
                    ms=4.4, lw=1.15, ls=ls, mfc="white")
        ax.set(xticks=range(len(SHOTS)), xticklabels=SHOTS, xlabel="Support per class")
    axes[0].set_ylabel("Calibrated NLL")
    _save(fig, axes, gen, "curves")
    fig, axes = _canvas()
    for ax, ds in zip(axes, DATASETS):
        for m, col, shape, ls in styles:
            xs = result[ds]["4"][m]["budget"]
            values = [xs[str(n)]["beta"] for n in BUDGETS]
            ax.plot(range(len(BUDGETS)), values, label=m, color=col, marker=shape,
                    ms=4.4, lw=1.15, ls=ls, mfc="white")
        ax.set(xticks=range(len(BUDGETS)), xticklabels=BUDGETS, xlabel="Calibration per class")
    axes[0].set_ylabel(r"Inverse temperature $\beta$")
    _save(fig, axes, gen, "beta")


def run(rows, out):
    import matplotlib as mpl

    result = summarize(rows)
    gen = Path(out) / "gen"
    gen.mkdir(parents=True, exist_ok=True)
    _tables(result, gen)
    with mpl.rc_context({"font.family": "DejaVu Sans", "font.size": 9,
                         "axes.titlesize": 9.5, "axes.labelsize": 9.1,
                         "xtick.labelsize": 8.1, "ytick.labelsize": 8.1,
                         "axes.labelpad": 3.5, "pdf.fonttype": 42}):
        _plots(result, gen)
    (Path(out) / "calibration.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf8", newline="\n")
    return result
