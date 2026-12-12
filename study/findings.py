"""Pair support draws and inspect the consequences of changing a readout."""
import numpy as np
from scipy.linalg import solve
from matplotlib.figure import Figure
from matplotlib import rc_context
from threadpoolctl import threadpool_limits
from corpus import CFG, load, encode, save, normalize

COLORS = ("#69768A", "#007B72", "#B14F2E", "#58468D")
MARKS = ("s--", "o-", "^:", "D-.")
DS = CFG["datasets"]
KS = CFG["shots"]
KEYS = CFG["methods"]


def table(folder, name, head, rows, fmt=None):
    def line(items):
        if len(items) != len(head):
            raise ValueError(f"列数不匹配 {name}")
        return " & ".join(str(v) for v in items) + r" \\"
    fmt = fmt or "l"+"r"*(len(head)-1)
    lines = [r"\begin{tabular}{@{}"+fmt+r"@{}}", r"\toprule", line(head), r"\midrule"]
    for row in rows:
        lines.append(line(row) if row else r"\midrule")
    lines.extend([r"\bottomrule", r"\end{tabular}"])
    (folder/(name+".tex")).write_text("\n".join(lines)+"\n", encoding="utf8")


def figure(fig, folder, name):
    fig.savefig(folder/(name+".pdf"), metadata={"CreationDate": None, "ModDate": None})


def axes(height=2.7):
    fig = Figure(figsize=(5.85, height), layout="constrained")
    return fig, fig.subplots(1, 2)


def summary(out, sets, metrics):
    a, b, deltas, twist, moves, per_class, trials = [], [], [], [], [], [], []
    stats = {}
    fig1, ax1 = axes(2.66)
    fig2, ax2 = axes(2.83)
    fig3, ax3 = axes(2.8)
    fig4, ax4 = axes(2.77)
    for j, ds in enumerate(DS):
        d = sets[ds]
        for subset, color, label, ls in zip(["pool", "dev", "test"], COLORS[1:],
                                            ["Pool", "Calibration", "Test"], ["-", "--", ":"]):
            counts = np.bincount(d["lengths"][d[subset]])
            x = np.arange(len(counts))
            ax1[j].step(x, counts.cumsum()/counts.sum()*100, where="post", c=color, ls=ls, lw=1.6, label=label)
        ax1[j].set(title=ds, xlabel="Tokens including special markers", ylabel="Cumulative share (%)")
        ax1[j].legend(frameon=False, loc="lower right", fontsize=8)
        y, h = d["labels"], d["pred"]
        correct = h == y
        if h.shape != (10, 5, 4, len(y)):
            raise ValueError("运行数量错误")
        stats[ds] = st = {}
        acc = 100*correct.mean(3)
        for mi, m in enumerate(KEYS):
            avg = acc[:, :, mi].mean(0)
            sd = acc[:, :, mi].std(0, ddof=1)
            ax2[j].errorbar(range(5), avg, yerr=sd, fmt=MARKS[mi], markersize=4, capsize=2,
                            color=COLORS[mi], lw=1.4, label=m)
        ax2[j].set(xticks=range(5), xticklabels=KS, xlabel="Support examples per class",
                   ylim=(15, 97), ylabel="Accuracy (%)", title=ds)
        ax2[j].legend(frameon=False, ncols=2, loc="lower right", fontsize=8)
        ax2[j].grid(axis="y", alpha=.2)
        for si, k in enumerate(KS):
            st[str(k)] = q = {}
            for mi, m in enumerate(KEYS):
                rows = [r for r in metrics if r["dataset"] == ds and r["method"] == m and r["k"] == k]
                if [r["seed"] for r in rows] != CFG["seeds"]:
                    raise ValueError("记录顺序错误")
                v = acc[:, si, mi]
                np.testing.assert_allclose(v, [r["raw"]["accuracy"]*100 for r in rows], atol=1e-10)
                q[m] = {"mean": float(v.mean()), "sd": float(v.std(ddof=1)),
                        "f1": float(np.mean([r["f1"] for r in rows])*100)}
            prefix = [ds if si == 0 else "", k]
            a.append(prefix + [f"{q[m]['mean']:.2f} $\\pm$ {q[m]['sd']:.2f}" for m in KEYS])
            b.append(prefix + [f"{q[m]['f1']:.2f}" for m in KEYS])
            z = correct[:, si, 1]
            vals = []
            for mi in (2, 3):
                v = correct[:, si, mi]
                u = v.astype(int)-z
                diff = u.mean(1)*100
                item = dict(gain=int((u==1).sum()), loss=int((u==-1).sum()),
                            tie_right=int((z & v).sum()), tie_wrong=int((~z & ~v).sum()),
                            positive=int((diff>0).sum()), lo=float(diff.min()), hi=float(diff.max()),
                            delta=float(diff.mean()), sd=float(diff.std(ddof=1)))
                q[KEYS[mi]]["paired"] = item
                vals.extend([f"{item['delta']:+.2f}", item["positive"]])
            deltas.append(prefix + vals)
        base = correct[:, 2, 1]
        for mi in (2, 3):
            u = correct[:, 2, mi].astype(int)-base
            it = st["4"][KEYS[mi]]["paired"]
            moves.append([ds, KEYS[mi], *[it[k] for k in ("tie_right","gain","loss","tie_wrong")],
                          f"{it['delta']:+.2f}"])
            amount = u.sum(0)
            twist.append([ds, KEYS[mi], *[int((np.sign(amount)==sign).sum()) for sign in (1, 0, -1)],
                          int(((u>0).any(0)&(u<0).any(0)).sum())])
            change = np.array([u[:, y==c].mean()*100 for c in range(y.max()+1)])
            st["4"][KEYS[mi]]["by_label"] = change.tolist()
            per_class.append([ds, KEYS[mi], int((change>0).sum()), int((change==0).sum()),
                              int((change<0).sum()), f"{change.min():+.2f}",
                              f"{np.median(change):+.2f}", f"{change.max():+.2f}"])
            ax4[j].plot(np.linspace(0,100,len(change)), np.sort(change), ["-", "--"][mi-2],
                        color=COLORS[mi], label=KEYS[mi]+" vs P", lw=1.5)
            ax3[j].plot(CFG["seeds"], u.mean(1)*100, MARKS[mi], markersize=4, color=COLORS[mi],
                        label=KEYS[mi]+" vs P", lw=1.3)
        for ax in [ax3[j], ax4[j]]:
            ax.axhline(0, color="#515966", linewidth=.7, zorder=-1)
            ax.set(ylabel="Accuracy change (pp)", title=ds)
            ax.legend(frameon=False, fontsize=8)
        ax3[j].set(xticks=[127,130,133,136], xlabel="Draw seed", ylim=(-6,1.7))
        ax4[j].set(xlabel="Class percentile", ylabel="Recall change (pp)", ylim=(-30,20))
        for r, seed in enumerate(CFG["seeds"]):
            trials.append([ds if not r else "", seed, *[f"{v:.2f}" for v in acc[r, 2]],
                           f"{acc[r,2,3]-acc[r,2,1]:+.2f}"])
    for fi, key in zip([fig1, fig2, fig3, fig4], ["lengths","accuracy","draws","class-rank"]):
        figure(fi, out, key)
    table(out,"accuracy",["数据集","$k$",*KEYS],a)
    table(out,"fscore",["数据集","$k$",*KEYS],b)
    table(out,"deltas",["数据集","$k$","C 净差","C 占优次数","R 净差","R 占优次数"],deltas)
    table(out,"moves",["数据集","方法","同对","纠正","新增错误","同错","净差"],moves)
    table(out,"twist",["数据集","方法","提高","持平","降低","双向变化"],twist)
    table(out,"perclass",["数据集","方法","提高","持平","降低","最小值","中位数","最大值"],per_class)
    table(out,"trials",["数据集","种子",*KEYS,"R 与 P 净差"],trials)
    return stats


def extension(cache, out, sets):
    """Exploration after the primary comparison. No method or lambda is tuned."""
    result = {}
    by_lam, by_norm, decontam, examples, paths, budgets = [], [], [], [], [], []
    fig, axs = axes(2.85)
    lams = [.1, 1., 10., 100., 1000.]
    for j, ds in enumerate(DS):
        d = load(cache, ds)
        vec = encode(d, cache)[0].astype(float)
        q = sets[ds]
        y = q["labels"]
        t = vec[d["test"]]
        results, nc, kept = [], [], []
        hit = (q["pred"][:, :, 1] == y).astype(int)
        for i, (lo, hi) in enumerate(zip(KS, KS[1:])):
            diff = hit[:, i+1] - hit[:, i]
            gain, loss = int((diff > 0).sum()), int((diff < 0).sum())
            budgets.append([ds if not i else "", f"{lo}--{hi}", (hi-lo)*len(d["names"]),
                            gain, loss, int(diff.sum(1).min()), f"{100*diff.mean():+.2f}"])
        canonical = [" ".join(s.lower().split()) for s in d["x"]]
        seen = {canonical[i] for i in np.r_[d["pool"],d["dev"]]}
        all_clean = np.array([canonical[i] not in seen for i in d["test"]])
        for si, ix in enumerate(q["support"]):
            x = vec[ix[:,:4]]
            sums = x.sum(1)
            unit = normalize(sums)
            raw = (t @ sums.T).round(12).argmax(1)
            p = (t @ unit.T).round(12).argmax(1)
            np.testing.assert_array_equal(p, q["pred"][si,2,1])
            gram = x.reshape(-1,384).T @ x.reshape(-1,384)
            row = []
            for lam in lams:
                w = solve(gram+lam*np.eye(384), sums.T, assume_a="pos")
                r = (t @ w).round(12).argmax(1)
                rn = (t @ normalize(w.T).T).round(12).argmax(1)
                if lam == 1:
                    np.testing.assert_array_equal(r, q["pred"][si, 2, 3])
                    nc.append([np.mean(v==y)*100 for v in (raw,p,r,rn)])
                row.append([(r==y).mean()*100, (rn==y).mean()*100,
                            (r!=raw).mean()*100, (rn!=p).mean()*100])
            results.append(row)
            kept.append((q["pred"][si,2][:,all_clean]==y[all_clean]).mean(1)*100)
        mat = np.mean(results, axis=0)
        norm = np.mean(nc, axis=0)
        result[ds] = {"lambda":mat.tolist(), "norm":norm.tolist(), "excluded":int((~all_clean).sum())}
        for li, lam in enumerate(lams):
            by_lam.append([ds if not li else "", f"{lam:g}", *[f"{v:.2f}" for v in mat[li]]])
        by_norm.append([ds,*[f"{v:.2f}" for v in norm]])
        decontam.append([ds, len(y), int((~all_clean).sum()), *[f"{v:.2f}" for v in np.mean(kept,0)]])
        for mi, ref in enumerate(["M","P"]):
            axs[j].semilogx(lams,mat[:,mi+2], MARKS[mi+1], markersize=4, color=COLORS[mi+1],
                            label=["R vs M","Q vs P"][mi])
        axs[j].set(title=ds, xlabel="Ridge penalty", ylabel="Different predictions (%)")
        axs[j].legend(frameon=False, fontsize=8)
        # Directional confusion pairs by label IDs, no quotation of the utterances.
        cases = []
        for mi in [1, 3]:
            matrix = np.zeros((len(d["names"]),)*2, int)
            np.add.at(matrix, (np.tile(y,10), q["pred"][:,2,mi].ravel()), 1)
            np.fill_diagonal(matrix,0)
            cases.append(matrix)
        drift = cases[1]-cases[0]
        result[ds]["contrasts"] = []
        for direction in [-1, 1]:
            a,b = np.unravel_index(np.argmax(drift*direction), drift.shape)
            result[ds]["contrasts"].append([int(a), int(b), d["names"][a], d["names"][b],
                                              int(cases[0][a,b]), int(cases[1][a,b])])
            examples.append([ds, int(a), int(b), cases[0][a,b], cases[1][a,b], int(drift[a,b])])
            p = q["pred"][:,2,1][:, y == a]
            r = q["pred"][:,2,3][:, y == a]
            paths.append([ds, int(a), int(b), int((p==a).sum()), int((r==a).sum()),
                          int(((p==b)&(r==a)).sum()), int(((p==a)&(r==b)).sum()),
                          int(((p==b)&(r==b)).sum())])
    figure(fig, out, "path")
    table(out,"ridge",["数据集",r"$\lambda$","R 准确率","Q 准确率","R 与 M 分歧","Q 与 P 分歧"],by_lam)
    table(out,"norm",["数据集","原始和 M","单位原型 P","岭回归 R","单位权向量 Q"],by_norm)
    table(out,"remove",["数据集","原测试数","排除数",*KEYS],decontam)
    table(out,"directions",["数据集","真实类号","输出类号","P 次数","R 次数","R 减 P"],examples)
    table(out,"routes",["数据集","$i$","$j$","P 对","R 对",r"$j\to i$",r"$i\to j$",r"$j\to j$"],paths)
    table(out,"budgets",["数据集","$k$","新增标注","纠正","新增错误","最小净增","净差"],budgets)
    return result


def run(cache, root, sets, metrics):
    out = root/"gen"
    out.mkdir(exist_ok=True, parents=True)
    with threadpool_limits(2, user_api="blas"), rc_context({
        "font.size":9,"axes.titlesize":10,"axes.labelsize":9,"xtick.labelsize":8.2,
        "ytick.labelsize":8.2,"pdf.fonttype":42,"axes.spines.top":False,"axes.spines.right":False}):
        stats = summary(out, sets, metrics)
        extra = extension(cache, out, sets)
    save(root/"scores.json", stats)
    save(root/"extension.json", extra)
    return stats,extra
