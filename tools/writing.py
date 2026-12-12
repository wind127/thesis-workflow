"""Build self-contained writing instructions from the public standard, offline."""

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODES = {
    "起草": "按本节问题安排段落与图表，材料不足处另记。只给有证据支持的候选正文，"
            "另附逐段依据、未核项及跨章回查位置。",
    "改稿": "先定位指定底稿的原段和相邻段，区分已采纳的后续修改。逐项说明哪些原句保留、"
            "哪些判断必须调整及原因。只给授权范围内的最小修订和复核位置，不整节换写。",
    "复核": "只读受审版本，不改写正文或源文件。逐条列出版本、位置、证据、影响、"
            "建议与复核方法。区分已核实、待查和不适用的项目，不给文风自动打分。下文的动作只作判断标准，"
            "涉及改写、投递数据或运行实验时仅列出建议，不执行这些操作。",
}


def sources():
    standard = (ROOT / "docs/writing-standard.md").read_text("utf8")
    checklist = (ROOT / "docs/writing-checklist.md").read_text("utf8")
    return standard, checklist


def tables(standard, checklist):
    checks = {}
    for number, task, evidence in re.findall(
            r"^\| (\d\d) \| ([^|\n]+) \| ([^|\n]+) \|$", checklist, re.M):
        if number in checks:
            raise ValueError("写作清单含重复编号")
        checks[number] = f"{task}。{evidence}"
    if set(checks) != {f"{i:02d}" for i in range(1, 32)}:
        raise ValueError("写作清单编号不完整")
    roles = {}
    covered = set()
    for role, ids, text in re.findall(
            r"^\| ([^|\n]+) \| (\d\d(?: \d\d)*) \| ([^|\n]+) \|$", standard, re.M):
        numbers = ids.split()
        if role in roles or len(set(numbers)) != len(numbers) or not set(numbers) <= checks.keys():
            raise ValueError("写作任务或检查项有误")
        roles[role] = (numbers, text)
        covered.update(numbers)
    if covered != checks.keys():
        raise ValueError("写作任务未覆盖完整清单")
    return roles, checks


def workspace_files():
    standard, checklist = sources()
    tables(standard, checklist)
    # A workspace can be moved away from the tool repository.
    checklist = checklist.replace("[整节写作示例](draft-to-section.md)", "任务")
    checklist = checklist.replace("](writing-standard.md)", "](AGENTS.md)")
    checklist = checklist.replace("../templates/", "")
    checklist = checklist.replace("[合成案例](../examples/README.md)", "合成案例")
    return {
        "AGENTS.md": standard.encode("utf8"),
        "writing-checklist.md": checklist.encode("utf8"),
    }


def brief(role, mode):
    standard, checklist = sources()
    roles, checks = tables(standard, checklist)
    if not role:
        return "可选写作任务\n" + "\n".join(roles)
    if role not in roles:
        raise ValueError("请选择以下写作任务之一 " + "、".join(roles))
    numbers, guidance = roles[role]
    prose = standard.partition("## 正文的语气和句间关系\n")[2].split("\n## ", 1)[0]
    if not prose.strip():
        raise ValueError("缺少行文要求")
    lines = [
        f"# {mode} · {role}", "",
        MODES[mode], "",
        "在允许的本地范围内核实当前目录、作者指定底稿、实现与实验记录、参考原文及正式稿入口。"
        "缺少证据时列明限制，不用示例数字替代。不得将受限原文、路径或身份信息带入公开内容。",
        "先明确上文留下的问题、本段所需的证据与下文用途。按同类段落的论证任务安排篇幅，"
        "字数和行数仅作参考。工作记录与正文分开。", "",
        guidance, "", "## 行文要求", "", prose.strip(), "", "## 本次核对", "",
        *(f"- {n}　{checks[n]}" for n in numbers),
    ]
    return "\n".join(lines)
