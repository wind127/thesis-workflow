"""Prepare matched excerpts for each reader and recompute published AI ratings."""
from hashlib import sha256
import argparse
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from tools.edition import members

DIM = ("研究问题","概念顺序","篇章论证","段落承接","专业表达","材料安排","证据约束","精炼程度")
WEIGHTS = (15,15,15,15,15,10,10,5)
BOOKS = ("study","vision")
READERS = ("p","q")
VERSIONS = ("original","revision")
FACTS = {
    "vision": "在冻结特征上训练线性头，两数据集、两表征、五轮随机类序。强长尾对照下按编码器顺序，"
              "先验校正在平衡测试集的宏 F1 均值增加 15.57、14.14 及 12.78、12.85 个百分点。"
              "按训练比例加权逐类召回率后，校正的准确率优势在四种条件下反转。"
              "百类测试集严格去重留 9986 行。W 与 RS 在百类 R18 对照有 8814 次判决不同，"
              "其中仅 W 正确 1953，仅 RS 正确 2041。五轮使用相同测试图像。等总量对照是事后补做。",
    "study": "CLINC150 与 BANKING77 为英文已知类意图识别，冻结同一句编码器。"
             "每类四例时 P 十轮准确率均值为 84.45% 和 74.16%，R 为 81.20% 和 71.48%。"
             "R 各有 36 和 28 类平均召回率提高。某一有向误判 51 次降至 21 次，原 51 次中 8 次纠正，"
             "25 次转向其他错类。单位尺度 NLL 为 4.496、3.905，固定尺度为 0.565、0.935，"
             "另取每类十条标签校准为 0.535、0.927。测试语句跨轮复用。"
}


def snippets(book, version):
    if version=="original":
        with ZipFile(ROOT/book/"showcase/latex-source.zip") as z:
            source = {n:z.read(n) for n in z.namelist() if n.endswith(".tex")}
    else:
        source = members(book)

    def text(file):
        return source[file+".tex"].decode("utf8").replace("\r\n","\n").strip()

    def section(file,n):
        return r"\section{" + text(file).split(r"\section{")[n].rstrip()

    def start(file,n=1):
        return r"\chapter{" + text(file).split(r"\chapter{")[n].split(r"\section{")[0].rstrip()

    study = book=="study"
    sample = {
        "A":text("gen/abstract" if study else "abstract"),
        "B":section("intro",1),
        "C":start("data" if study else "method")+"\n\n"+start("method",1 if study else 2),
        "D":section("results",4 if study else 5),
        "E":text("calibration" if study else "analysis").split(r"\section{本章小结}")[-1],
        "F":section("discussion",1),
    }

    # Keep the exact excerpts the readers saw. The two copyedits to the
    # final study paper were made only after the readers submitted scores.
    if study and version=="revision":
        for edit in json.loads((HERE/"after-reading.json").read_text("utf8")):
            k = edit["fragment"]
            check(sample[k].count(edit["published"])==1)
            sample[k] = sample[k].replace(edit["published"],edit["reviewed"])
    return sample


def labels(reader,book):
    return VERSIONS if (reader=="p")==(book=="vision") else VERSIONS[::-1]


def packet(reader):
    data = {}
    for book in BOOKS:
        left,right = labels(reader,book)
        data[book] = {"facts":FACTS[book],"L":snippets(book,left),"R":snippets(book,right)}
    return data


def fingerprint(reader):
    canonical = json.dumps(packet(reader),ensure_ascii=False,sort_keys=True)
    return sha256(canonical.encode()).hexdigest()


def check(condition):
    if not condition:
        raise ValueError("请检查评阅记录、输入版本或评分范围")


def assess(row):
    check(isinstance(row,dict) and set(row)=={"scores","notes","blockers"})
    scores, notes, blockers = row["scores"], row["notes"], row["blockers"]
    check(isinstance(scores,list) and len(scores)==len(DIM) and
          all(type(x) is int and 0<=x<=10 for x in scores))
    check(isinstance(notes,list) and len(notes)==len(DIM) and
          all(isinstance(t,str) and t.strip() for t in notes))
    check(isinstance(blockers,list) and all(isinstance(s,str) and s.strip() for s in blockers))
    total = sum(m*w for m,w in zip(scores,WEIGHTS))/10
    return dict(total=total, passes=total>=80 and min(scores)>=7 and not blockers,
                minimum=min(scores), scores=scores)


def compute():
    results = {}
    files = [HERE/"reading.md"]
    for reader in READERS:
        files.append(HERE/"reviews"/(reader+".json"))
        marks = json.loads(files[-1].read_text("utf8"))
        check(set(marks)==set(BOOKS))
        results[reader] = {}
        for book in BOOKS:
            out = {}
            check(set(marks[book])=={"L","R"})
            for side,edition in zip("LR",labels(reader,book)):
                out[edition] = assess(marks[book][side])
            results[reader][book]=out
    hashes = {f.name:sha256(f.read_text("utf8").encode()).hexdigest() for f in files}
    return dict(ratings=results, inputs={r:fingerprint(r) for r in READERS}, files=hashes)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--reader",choices=READERS)
    args=cli.parse_args()
    if args.reader:
        print(json.dumps(packet(args.reader),ensure_ascii=False,indent=2))
    else:
        observed=compute()
        check(json.loads((HERE/"long-results.json").read_text("utf8"))==observed)
        print(json.dumps(observed,indent=2))
