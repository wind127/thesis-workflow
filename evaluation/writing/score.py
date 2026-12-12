"""Score archived independent AI judgements. No model, network or new writing."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import re
from pathlib import Path
from statistics import mean

BASE = Path(__file__).resolve().parent
VERSIONS = ("before", "after")
READERS = ("j1", "j2")
DIMENSIONS = ("事实", "论证", "行文", "边界", "任务")
IDS = [f"W{k:02}" for k in range(1, 15)]


def require(condition, what):
    if not condition:
        raise ValueError(what)


def unique(items):
    obj = dict(items)
    require(len(obj)==len(items), "JSON 中存在重复字段")
    return obj


def read(name):
    return json.loads((BASE/name).read_text("utf8"), object_pairs_hook=unique)


def rows(name):
    data = read(name)
    require([r["id"] for r in data] == IDS, name+" 的题号有误")
    return {r["id"]:r for r in data}


def positions(reader, key):
    # Seven items per orientation. The second reviewer receives the reverse.
    order = sorted(IDS, key=lambda k:sha256(("thesis-14-v1/"+k).encode()).digest())
    flip = (order.index(key) < 7) != (reader == "j2")
    return dict(zip(("L", "R"), reversed(VERSIONS) if flip else VERSIONS))


def answers():
    data = {v:rows("answers/"+v+".json") for v in VERSIONS}
    for group in data.values():
        for r in group.values():
            require(set(r)=={"id","text"} and isinstance(r["text"],str) and r["text"].strip(),
                    "答卷空缺或字段有误")
    return data


def packet(reader):
    data = answers()
    return [dict(case, **{side:data[v][k]["text"] for side,v in positions(reader,k).items()})
            for k,case in rows("cases.json").items()]


def validate(item):
    require(set(item)=={"scores","fatal","note"} and type(item["fatal"]) is bool,
            "评语字段或致命错误标记无效")
    marks = item["scores"]
    require(isinstance(marks,list) and len(marks)==len(DIMENSIONS) and
            all(type(s) is int and 0<=s<=2 for s in marks), "分值有误")
    require(isinstance(item["note"],str) and item["note"].strip(), "缺少评阅依据")
    return {"marks":marks, "total":sum(marks),
            "ok":sum(marks)>=8 and marks[0]==2 and min(marks)>0 and not item["fatal"],
            "fatal":item["fatal"]}


def grade():
    data = {k:{v:[] for v in VERSIONS} for k in IDS}
    for reader in READERS:
        for key, pair in rows("reviews/"+reader+".json").items():
            require(set(pair)=={"id","L","R"}, "评阅必须覆盖两边")
            for side,v in positions(reader,key).items():
                data[key][v].append(validate(pair[side]))
    result = {}
    per_item = {}
    for v in VERSIONS:
        groups = [data[k][v] for k in IDS]
        ratings = [item for g in groups for item in g]
        result[v] = {
            "mean":round(mean(r["total"] for r in ratings),3),
            "dimensions":{d:round(mean(r["marks"][i] for r in ratings),3)
                          for i,d in enumerate(DIMENSIONS)},
            "joint_pass":sum(all(m["ok"] for m in g) for g in groups),
            "disagree":sum(a["ok"]!=b["ok"] for a,b in groups),
            "fatal_items":[k for k in IDS if any(a["fatal"] for a in data[k][v])],
        }
    moves = Counter()
    for key, item in data.items():
        pair = {v:{"total":[r["total"] for r in item[v]],"pass":[r["ok"] for r in item[v]]}
                for v in VERSIONS}
        change = sum(pair["after"]["total"])-sum(pair["before"]["total"])
        moves["up" if change>0 else "down" if change<0 else "same"]+=1
        per_item[key] = pair
    return dict(summary=result, paired={k:moves[k] for k in ("up","same","down")}, items=per_item)


def delivery():
    """Descriptive follow-up only. Never included in the five primary scores."""
    result = {}
    cases = rows("cases.json")
    for version, answer in answers().items():
        lengths, retained = {}, []
        for key, case in cases.items():
            text = answer[key]["text"]
            limit = re.search(r"(\d+)字",case["input"])
            if limit:
                body = re.split(r"\n(?:核查依据与待核项|修改说明)\n",text)[0]
                def count(raw):
                    if key=="W08":
                        raw = re.sub(r"\\\(.*?\\\)", "", raw, flags=re.S)
                    return len(re.sub(r"\s+", "", raw))
                lengths[key] = [int(limit[1]),count(text),count(body)]
            if case["mode"]=="改稿":
                first = case["input"].split("“",1)[1].split("。",1)[0]+"。"
                if first in text.split("\n",1)[0]:
                    retained.append(key)
        result[version] = dict(lengths=lengths, retained=retained,
            whole=sum(n<=max_n for max_n,n,_ in lengths.values()),
            body=sum(n<=max_n for max_n,_,n in lengths.values()))
    return result


def verify():
    for name,expected in read("frozen.json").items():
        require(sha256((BASE/name).read_bytes()).hexdigest()==expected, "冻结材料发生变化")
    answers()
    rows("cases.json")
    require(delivery()==read("delivery.json"), "补充检查记录不符")
    current = grade()
    require(current == read("results.json"), "逐题评分与登记结果不符")
    for name,h in read("observations.json").items():
        require(sha256((BASE/name).read_bytes()).hexdigest()==h, "答卷或评分记录发生变化")
    return current


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reader",choices=READERS)
    p = parser.parse_args()
    if p.reader:
        print(json.dumps(packet(p.reader),ensure_ascii=False,indent=2))
    else:
        res = verify()
        print(json.dumps({"summary":res["summary"],"paired":res["paired"]},ensure_ascii=False,indent=2))
