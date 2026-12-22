"""6단계. 판정 AI 에게 「알아서 다 봐라」 대신 줄 점검표를 만든다.

Q 질문이 요구한 것 · S SQL 의 구성 요소 · R 지켜야 할 정의와 규칙 · B 답의 문장. 번호를 붙여 고정하고 지문을 남긴다.
"""
import json
import re

import sqlglot
import yaml
from sqlglot import exp

from harness.prepare import fingerprint


def sql_parts(sql):
    """글자를 찾지 않고 구문을 읽는다. 주석에 적힌 조건과 실제로 실행되는 조건을 구분하기 위해서다.
    표준 문법으로 읽는다. DuckDB 문법에서는 테이블 이름 install 이 예약어라 읽지 못한다."""
    tree, parts = sqlglot.parse_one(sql), []
    text = lambda node: node.sql(comments=False)
    for where in tree.find_all(exp.Where):
        conditions = where.this.flatten() if isinstance(where.this, exp.And) else [where.this]
        parts += [("조건", text(c)) for c in conditions]
    parts += [("이음", text(j)) for j in tree.find_all(exp.Join)]
    parts += [("묶음", text(g)) for g in tree.find_all(exp.Group)]
    for select in tree.find_all(exp.Select):
        parts += [("계산", text(c)) for c in select.selects if c.find(exp.AggFunc)]
    return list(dict.fromkeys(parts))


def rules(definition, case):
    """질문과 결과 칸에 이름이 나온 지표의 뜻, SQL 이 조건으로 쓴 칸의 설명, 공통 규칙."""
    view = yaml.safe_load(definition)
    asked = case["question"] + " " + " ".join(case["columns"])
    found = []
    for t in view["tables"]:
        for m in t["metrics"]:
            if any(n in asked for n in [m["label"], *m.get("synonyms", [])]):
                found.append(f"{m['label']}: {m['description']}")
    where = " ".join(p for kind, p in sql_parts(case["agent"]["sql"]) if kind == "조건")
    for t in view["tables"]:
        for k in ("dimensions", "facts", "time_dimensions"):
            for c in t.get(k, []):
                if re.search(rf"\b{c['name']}\b", where):
                    found.append(f"{c['name']}: {c['description']}")
    found += [line.strip() for line in view["module_custom_instructions"]["sql_generation"].splitlines() if line.strip()]
    return list(dict.fromkeys(found))


def sentences(answer):
    return [s.strip() for s in re.split(r"(?<=[.?!])\s+", answer.strip()) if s.strip()]


def build(case, definition):
    for need in case["check"]["requirements"]:
        if need["quote"] not in case["question"]:
            raise ValueError(f"질문에 없는 요구다: {need['quote']}")
    name = lambda letter, items: {f"{letter}{i:02d}": v for i, v in enumerate(items, 1)}
    lists = {"Q": name("Q", [f"{n['need']} ← 「{n['quote']}」" for n in case["check"]["requirements"]]),
             "S": name("S", [f"{kind}: {part}" for kind, part in sql_parts(case["agent"]["sql"])]),
             "R": name("R", rules(definition, case)),
             "B": name("B", sentences(case["agent"]["answer"]))}
    return {"lists": lists, "fingerprint": fingerprint(json.dumps(lists, ensure_ascii=False, sort_keys=True))}
