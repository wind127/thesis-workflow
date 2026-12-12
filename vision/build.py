"""Turn per-example predictions into paired analyses, vector figures and a XeLaTeX study."""
import argparse
import csv
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
D = ("C10","C100")
B = ("R18","MV2")
R = (1,10,100)
M = "CE W05 W RS FL LA05 LA LA15".split()
COLS = "acc macro head tail".split()
COLORS = ["#24364a","#95761d","#ac430d","#137455","#755695","#527faf","#0062a6","#a13f76"]
MARK = "os^DvpX*"
PANELS = [(d,b) for d in range(2) for b in range(2)]
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9.5,"axes.spines.top":False,
                     "axes.spines.right":False,"axes.edgecolor":"#63778b","axes.linewidth":.65,
                     "pdf.fonttype":42,"axes.labelcolor":"#162f48","text.color":"#162f48",
                     "xtick.color":"#334b60","ytick.color":"#334b60","axes.titleweight":"bold"})


def digest(out):
    overlap = json.loads((HERE / "overlap.json").read_text("utf-8-sig"))
    runs = np.zeros((2,2,3,5,8,4))
    byrank = np.zeros((2,2,5,8,10))
    moves = np.zeros((2,2,4), int)
    clean = np.zeros((2,2,5,8))
    strict = np.zeros_like(clean)
    target = np.zeros((2,2,5,8))
    classcase = []
    for d,ds in enumerate(D):
        with np.load(out / (ds+".npz")) as data:
            y, P, rank, counts = (data[k] for k in ("truth","pred","rank","counts"))
        c = rank.shape[-1]
        keep = np.ones(len(y), bool)
        keep[overlap[ds]["exclude"]] = False
        retained = np.ones(len(y),bool)
        retained[overlap[ds]["strict"]] = False
        support_strict = np.bincount(y[retained],minlength=c)
        support = np.bincount(y[keep], minlength=c)
        for b in range(2):
            ok = P[b,2] == y
            a, z = ok[:,0], ok[:,6]
            moves[d,b] = [(a&z).sum(), (~a&z).sum(), (a&~z).sum(), (~a&~z).sum()]
            for j in range(3):
                for s in range(5):
                    for m,p in enumerate(P[b,j,s]):
                        good = p == y
                        tp = np.bincount(y[good], minlength=c)
                        rec = tp[rank[s]] / (10000//c)
                        f1 = 2*tp / (10000//c+np.bincount(p,minlength=c))
                        runs[d,b,j,s,m] = [100*good.mean(),100*f1.mean(),100*rec[:c//5].mean(),100*rec[-(c//5):].mean()]
                        if j != 2:
                            continue
                        byrank[d,b,s,m] = 100*rec.reshape(10,-1).mean(1)
                        target[d,b,s,m] = 100*np.average(tp/(10000//c), weights=counts[j,s])
                        tp2 = np.bincount(y[good & keep],minlength=c)
                        clean[d,b,s,m] = (200*tp2/(support+np.bincount(p[keep],minlength=c))).mean()
                        tp3 = np.bincount(y[good & retained],minlength=c)
                        strict[d,b,s,m] = (200*tp3/(support_strict+np.bincount(p[retained],minlength=c))).mean()
                        if s == b == d == 0 and m in (0,6,7):
                            for k,cl in enumerate(rank[s]):
                                classcase.append([M[m],k+1,int(cl),int(counts[j,s,cl]),int(tp[cl]),
                                                  int((p==cl).sum()-tp[cl]),float(100*f1[cl])])
    tab(out,"strict",["骨干","策略","官方集","去重后","严格剔除"],
        [[B[b],M[m],*[f"{x[1,b,:,m].mean():.4f}" for x in (runs[:,:,2,:,:,1], clean, strict)]]
         for b in range(2) for m in (0,3,6)])
    keys = np.ndindex(runs.shape[:-1])
    with (out / "metrics.csv").open("w",encoding="utf8",newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["dataset","backbone","ratio","seed","method"]+COLS)
        for d,b,j,s,m in keys:
            writer.writerow([D[d], B[b], R[j], 41+s, M[m]]+[f"{v:.6f}" for v in runs[d,b,j,s,m]])
    extra = dict(moves=moves.tolist(), per_decile=byrank.tolist(), train_prior_acc=target.tolist(),
                 excluded=overlap, clean_macro=clean.tolist(), strict_macro=strict.tolist(), case=classcase)
    (out/"detail.json").write_text(json.dumps(extra,ensure_ascii=False,indent=1)+"\n",encoding="utf8",newline="\n")
    return runs, moves, byrank, target, clean, classcase


def fmt(x):
    return f"{x:.2f}"


def tab(out, key, cols, body):
    text = [r"\begin{tabular}{"+("l"+"r"*(len(cols)-1))+"}",r"\toprule",
            " & ".join(cols)+r" \\",r"\midrule"]
    for row in body:
        text.append(" & ".join(str(x) for x in row)+r" \\")
    text.extend([r"\bottomrule",r"\end{tabular}"])
    (out/(key+".tex")).write_text("\n".join(text)+"\n",encoding="utf8",newline="\n")


def spread(v):
    return "$"+fmt(v.mean())+r"\pm "+fmt(v.std(ddof=1))+"$"


def tables(out, runs, moves, byrank, target, clean, case):
    avg = runs.mean(3)
    tab(out,"summary",["数据集","骨干","长尾比","准确率","宏 F1","头部召回","尾部召回"],
        [[D[d],B[b],R[j],*map(fmt,avg[d,b,j,0])] for d,b in PANELS for j in range(3)])
    paired = runs[:,:,2,:,6,1] - runs[:,:,2,:,0,1]
    tab(out,"paired",["数据集","骨干","41","42","43","44","45","均差","标准差"],
        [[D[d],B[b],*map(fmt,x),fmt(x.mean()),fmt(x.std(ddof=1))]
         for d,b in PANELS for x in [paired[d,b]]])
    tab(out,"moves",["数据集","骨干","均正确","纠正","新增错误","均错误"],
        [[D[d],B[b],*moves[d,b]] for d,b in PANELS])
    for d,ds in enumerate(D):
        tab(out,"macro"+ds[1:],["骨干","策略","平衡","长尾比 10","长尾比 100"],
            [[B[b],M[m],*[spread(runs[d,b,j,:,m,1]) for j in range(3)]]
             for b in range(2) for m in range(8)])
        tab(out,"ends"+ds[1:],["骨干","策略","准确率","宏 F1","头部召回","尾部召回"],
            [[B[b],M[m],*map(fmt,avg[d,b,2,m])] for b in range(2) for m in range(8)])
    tab(out,"pixels",["骨干","策略","原集合","去重后","差值","最大绝对差"],
        [[B[b],M[m],fmt(x.mean()),fmt(y.mean()),f"{(y-x).mean():+.4f}",f"{np.max(np.abs(y-x)):.4f}"]
         for b in range(2) for m in range(8)
         for x,y in [(runs[1,b,2,:,m,1],clean[1,b,:,m])]])
    tab(out,"example",["秩","类别","样本数","CE 命中","误报","LA 命中","误报","LA15 命中","误报"],
        [[x[1],x[2],x[3],x[4],x[5],y[4],y[5],z[4],z[5]] for x,y,z in zip(case,case[10:],case[20:])])
    tab(out,"prior",["数据集","骨干","策略","均匀","混合","训练先验"],
        [[D[d],B[b],M[m],fmt(x),fmt(.5*(x+y)),fmt(y)] for d,b in PANELS
         for m in [0,2,3,6,7] for x,y in [(avg[d,b,2,m,0],target[d,b,:,m].mean())]])
    for d,ds in enumerate(D):
        for b,bs in enumerate(B):
            tab(out,"grid"+ds+bs,["长尾比","策略","准确率","宏 F1","头部召回","尾部召回"],
                [[R[j],M[m],*[spread(runs[d,b,j,:,m,i]) for i in range(4)]]
                 for j in range(3) for m in range(8)])


def panels(rows=2, cols=2, height=4.55):
    fig, axes = plt.subplots(rows, cols, figsize=(6.45,height), layout="constrained", squeeze=False)
    for ax in axes.flat:
        ax.grid(axis="y",color="#dce4e9",lw=.65)
        ax.set_axisbelow(True)
        ax.tick_params(labelsize=8.5,pad=2)
    return fig, axes


def finish(out, name, fig, series=None):
    if series:
        handles = [Line2D([0],[0],color=COLORS[m],marker=MARK[m],markersize=5,linewidth=1.3,
                   linestyle=("none" if name=="frontier" else "--"
                              if (name=="roles" and m in (2,4,5,7)) or (name=="shift" and m in (2,7))
                              or (name=="ranks" and m==2) else "-"),
                   label=M[m]) for m in series]
        fig.legend(handles=handles,ncols=min(4,len(series)),loc="outside lower center",
                   frameon=False,fontsize=9,columnspacing=1.4)
    fig.savefig(out/f"{name}.pdf",metadata={"CreationDate":None,"Creator":"Thesis Workflow"})
    plt.close(fig)


def charts(out,runs,moves,byrank,target,clean,case):
    avg = runs.mean(3)
    for name in ["gains","roles","frontier","shift"]:
        fig, axes = panels(height=4.95)
        for d,b in PANELS:
            ax = axes[d,b]
            ax.set_title(f"{D[d]}   /   {B[b]}",loc="left",fontsize=10)
            if name == "gains":
                for i,m in enumerate([6,2,3,4]):
                    diff = runs[d,b,2,:,m,1]-runs[d,b,2,:,0,1]
                    ax.scatter(i+np.linspace(-.15,.15,5),diff,facecolors="none",edgecolors=COLORS[m],s=19)
                    ax.plot([i-.26,i+.26],[diff.mean()]*2,lw=2.1,c=COLORS[m])
                ax.axhline(0,c="#625649",lw=.8)
                ax.set(xticks=range(4),xticklabels=["LA","W","RS","FL"],ylim=(-2,22))
                if b==0:
                    ax.set_ylabel("Macro F1 gain (pp)")
            if name == "roles":
                for m in [7,4,1,2,3,0,5,6]:
                    ax.plot(range(3),avg[d,b,:,m,1],marker=MARK[m],ms=4,lw=1.3,
                            c=COLORS[m],ls="--" if m in (2,4,5,7) else "-")
                ax.set(xticks=range(3),xticklabels=R,ylim=[61,85] if d==0 else [28,62])
                if b==0:
                    ax.set_ylabel("Macro F1 (%)")
                if d==1:
                    ax.set_xlabel("Imbalance ratio")
            if name == "frontier":
                ax.plot(*avg[d,b,2,[0,5,6,7],2:4].T,color="#798294",lw=1.2,ls="--",zorder=0)
                for m in range(8):
                    ax.scatter(*avg[d,b,2,m,2:],color=COLORS[m],marker=MARK[m],s=34,
                               edgecolor="white",linewidth=.4)
                ax.set(xlim=[43,102],ylim=[-4,104],yticks=range(0,101,20))
                if not b:
                    ax.set_ylabel("Tail recall (%)")
                if d==1:
                    ax.set_xlabel("Head recall (%)")
            if name == "shift":
                for m in (0,2,3,6,7):
                    x,y = avg[d,b,2,m,0],target[d,b,:,m].mean()
                    ax.plot([0,.5,1],[x,.5*(x+y),y],color=COLORS[m],marker=MARK[m],ms=4,
                            ls="--" if m in (2,7) else "-",lw=1.5)
                ax.set(xticks=[0,.5,1],ylim=[61,93] if d==0 else [34,71])
                if d==1:
                    ax.set_xlabel("Training prior weight")
                if not b:
                    ax.set_ylabel("Accuracy (%)")
        finish(out,name,fig,None if name=="gains" else ([0,2,3,6,7] if name=="shift" else list(range(8))))
    fig,axes = panels(1,2,2.85)
    for d,ax in enumerate(axes.flat):
        ax.set_title(D[d],loc="left",fontsize=10)
        for m in (0,2,3,6):
            ax.plot(np.arange(1,11),byrank[d,:,:,m].mean((0,1)),marker=MARK[m],color=COLORS[m],ms=4,
                    ls="--" if m==2 else "-",lw=1.35)
        ax.set(xticks=range(1,11),ylim=(-3,103),xlabel="Rank group")
        if d==0:
            ax.set_ylabel("Recall (%)")
    finish(out,"ranks",fig,[0,2,3,6])
    fig, axes = panels(1,2,2.85)
    for m,offset in zip([0,6,7],[0,10,20]):
        for k,ax in enumerate(axes.flat):
            ax.plot(range(1,11),[x[k+4] for x in case[offset:offset+10]],lw=1.35,
                    marker=MARK[m],color=COLORS[m],ms=4)
            ax.set(xlabel="Rank",xticks=range(1,11))
            ax.set_title(["True positives","False positives"][k],loc="left",fontsize=10)
            ax.set_ylim(bottom=0)
    finish(out,"case",fig,[0,6,7])




def additional(out):
    strict = json.loads((HERE/"overlap.json").read_text("utf8"))
    splitrows, coverage, effect, decomposition, clean_effect = [], [], [], [], []
    mat = np.zeros((2,2,2,5,5))
    with np.load(out/"control.npz") as ref:
        for d,ds in enumerate(D):
            c = int(ds[1:])
            y0, y1 = ref[ds+"_train"], ref[ds+"_pred"]
            with np.load(out/(ds+".npz")) as z:
                t,p,orig = z["truth"],z["pred"],z["train"]
            keep = np.ones(len(t),bool)
            keep[strict[ds]["strict"]] = False

            def score(pred, include=slice(None)):
                y = t[include]
                pr = pred[include]
                hits = np.bincount(y[y==pr],minlength=c)
                size = np.bincount(y,minlength=c)+np.bincount(pr,minlength=c)
                return 200*hits/size

            for j in range(2):
                shared = (y0[j] & orig[j+1]).sum(-1)
                n = int(y0[j,0].sum())
                assert min(shared)==max(shared)
                splitrows.append([ds,R[j+1],n,n//c,n%c,shared[0],n-shared[0],fmt(100*shared[0]/n)])
            for b,bs in enumerate(B):
                for s in range(5):
                    rs,la = p[b,2,s,[3,6]]
                    zero = np.bincount(la,minlength=c)==0
                    delta = score(rs)-score(la)
                    coverage.append([ds,bs,s+41,int(zero.sum()),int((score(rs)[zero]>0).sum()),
                                     *[f"{v:.4f}" for v in (delta[zero].sum()/c,
                                                              delta[~zero].sum()/c,delta.mean())]])
                for j in range(2):
                    strict_rows = []
                    for s in range(5):
                        methods = [p[b,0,s,0],y1[b,j,s],*p[b,j+1,s,[0,3,6]]]
                        mat[d,b,j,s] = [score(m).mean() for m in methods]
                        strict_rows.append([score(m,keep).mean() for m in methods])
                    values = mat[d,b,j]
                    effect.append([ds,bs,R[j+1],*map(fmt, values.mean(0))])
                    a,u,l,r,h = values.T
                    decomposition.append([ds,bs,R[j+1],*[spread(v) for v in (a-u,u-l,u-r,u-h)]])
                    clean_effect.append([ds,bs,R[j+1],*map(fmt,np.mean(strict_rows,axis=0))])
    tab(out,"coverage",["数据集","骨干","种子","未报","获命中","未报组","其余组","合计"],coverage[10:])
    tab(out,"members",["数据集","比例","总数","基数","余数","共有","替换","重合率"],splitrows)
    label = ["数据集","骨干","比例","全量","近均衡","长尾 CE","长尾 RS","长尾 LA"]
    tab(out,"matched",label,effect)
    tab(out,"byseed",["数据集","骨干","比例","41","42","43","44","45"],
        [[D[d],B[b],R[j+1],*map(fmt,row[:,1]-row[:,2])]
         for d,b in PANELS for j,row in enumerate(mat[d,b])])
    tab(out,"cleancontrol",label,clean_effect[4:])
    tab(out,"parts",["数据集","骨干","比例","全量减近均衡","减 CE","减 RS","减 LA"],decomposition)
    (out/"extension.json").write_text(json.dumps(dict(coverage=coverage, members=splitrows,
        macro=mat.tolist(),filtered=clean_effect),indent=1,default=int)+"\n",encoding="utf8",newline="\n")
    fig,axes = panels(height=4.8)
    for d,b in PANELS:
        ax = axes[d,b]
        ax.set_title(f"{D[d]}   /   {B[b]}",loc="left",fontsize=10)
        for j in range(2):
            color = ["#066961","#b04425"][j]
            y = mat[d,b,j]
            for s in range(5):
                ax.plot(range(3),y[s,:3],color=color,alpha=.32,lw=.85)
            ax.plot(range(3),y[:,:3].mean(0),color=color,lw=2,marker=["o","^"][j],ms=5,
                    label=f"IR {R[j+1]}")
        ax.set(xticks=range(3),xticklabels=["Full","Matched","Long tail"],ylim=(59,87) if not d else (26,63))
        if b==0:
            ax.set_ylabel("Macro F1 (%)")
        if b==0 and d==0:
            ax.legend(loc="lower left",frameon=False,fontsize=8)
    finish(out,"pathways",fig)


def build(out):
    additional(out)
    data = digest(out)
    tables(out,*data)
    charts(out,*data)
    sources = sorted((HERE / "book").glob("*.tex"))
    for p in sources:
        shutil.copyfile(p,out/p.name)
    # Archive only the files explicitly referenced by this project, never run caches.
    body = "\n".join(p.read_text("utf8") for p in sources)
    tables_used = re.findall(r"\\vtable\{([A-Za-z0-9]+)\}",body)
    figures = re.findall(r"\\vplot\{([A-Za-z0-9]+)\}",body)
    files = [p.name for p in sources]+[n+".tex" for n in tables_used]+[n+".pdf" for n in figures]
    if len(files)!=len(set(files)):
        raise ValueError("duplicate artifact")
    for i in range(3):
        with (out/"compile.txt").open("wb") as log:
            subprocess.run(["xelatex","-no-shell-escape","-halt-on-error","-interaction=nonstopmode",
                            "main.tex"],cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True)
    log = (out/"main.log").read_text("utf8",errors="replace")
    if re.search(r"undefined (references|citations)|Missing character:|multiply defined",log):
        raise ValueError("unresolved manuscript, inspect main.log")
    with zipfile.ZipFile(out/"latex-source.zip","w",zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):
            z.write(out/name,name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    a = parser.parse_args()
    build(a.directory.resolve())
