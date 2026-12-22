"""4 · 5단계. 검산 결과와 에이전트가 받았던 결과를 칸마다 맞대고, 어긋나면 데이터가 바뀐 것인지 확인한다. AI 는 없다."""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from harness.db import ask


def number(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        return Decimal(str(v).replace(",", "").rstrip("%"))
    except InvalidOperation:
        return None


def places(values):
    """에이전트가 보여 준 자릿수. 그 자릿수까지 같아야 일치다. 허용 오차는 두지 않는다."""
    shown = [number(v) for v in values]
    return max((-n.as_tuple().exponent for n in shown if n is not None), default=0)


def same(mine, theirs, digits):
    a, b = number(theirs), number(mine)
    if a is None or b is None:
        return (theirs is None) == (mine is None) and str(theirs).strip() == str(mine).strip()
    return b.quantize(Decimal(1).scaleb(-max(digits, 0)), ROUND_HALF_UP) == a


def compare(agent, check, keys):
    """일치 · 불일치 · 미완료. 짝을 짓지 못한 것을 「일치」로 세지 않는다."""
    out = {"status": "미완료", "cells": [], "missing": [], "extra": [], "compared": 0, "different": 0, "why": ""}
    lacking = [c for c in agent["cols"] if c not in check["cols"]]
    if lacking:
        return {**out, "why": f"검산에 없는 칸: {', '.join(lacking)}"}
    key = lambda table, row: tuple(str(row[table["cols"].index(k)]).strip() for k in keys)
    ours = {}
    for r in check["rows"]:
        ours.setdefault(key(check, r), []).append(r)
    theirs = [key(agent, r) for r in agent["rows"]]
    if any(len(v) > 1 for v in ours.values()) or len(set(theirs)) < len(theirs):
        return {**out, "why": "같은 이름의 행이 두 번 있어 짝을 지을 수 없다"}
    digits = {c: places(r[i] for r in agent["rows"]) for i, c in enumerate(agent["cols"])}
    for k, row in zip(theirs, agent["rows"]):
        pair = ours.pop(k, [None])[0]
        line = []
        for c, v in zip(agent["cols"], row):
            mine = pair[check["cols"].index(c)] if pair else None
            state = "기준" if c in keys else "짝 없음" if pair is None else "같음" if same(mine, v, digits[c]) else "다름"
            line.append({"agent": v, "check": mine, "state": state})
        out["cells"].append(line)
        if pair is None:
            out["extra"].append(list(k))
    out["missing"] = [[rows[0][check["cols"].index(c)] for c in agent["cols"]] for rows in ours.values()]
    flat = [c["state"] for line in out["cells"] for c in line]
    out["compared"], out["different"] = flat.count("같음") + flat.count("다름"), flat.count("다름")
    if not out["compared"]:
        return {**out, "why": "비교한 칸이 하나도 없다"}
    out["status"] = "불일치" if out["different"] or out["missing"] or out["extra"] else "일치"
    return out


def asked_again(con, agent_sql, stored):
    """에이전트의 SQL 을 지금 다시 돌린다. 그때와 다르면 질문한 뒤에 데이터가 바뀐 것이다. 원인을 정하지는 않는다."""
    now = ask(con, agent_sql)
    return {"unchanged": [list(map(str, r)) for r in now["rows"]] == [list(map(str, r)) for r in stored["rows"]], "rows": len(now["rows"])}
