"""3단계. 검산 AI 가 SQL 을 낸 뒤의 자기 점검. 값은 보지 않고 모양만 본다.   python -m harness.selfcheck <건>"""
import json
import re
import sys

import sqlglot
from sqlglot import exp

from harness.db import ROOT

TODAY = (exp.CurrentDate, exp.CurrentTimestamp, exp.CurrentTime)


def selfcheck(spec, sql, columns):
    bad = []
    tree = sqlglot.parse_one(sql)
    names = [c.alias_or_name for c in tree.selects]
    if names != columns:
        bad.append(f"칸 이름이 다르다: {names}")
    if any(tree.find_all(*TODAY)):
        bad.append("실행하는 날에 따라 달라지는 함수를 썼다")
    if any(tree.find_all(exp.Round)):
        bad.append("값을 미리 반올림했다")
    for day in re.findall(r"\d{4}-\d{2}-\d{2}", spec["period"]):
        if day not in sql:
            bad.append(f"해석에 적은 날짜 {day} 가 SQL 에 없다")
    return bad


if __name__ == "__main__":
    folder = ROOT / "runs" / sys.argv[1] / "check"
    spec = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
    problems = selfcheck(spec, (folder / "check.sql").read_text(encoding="utf-8"), spec["columns"])
    print("\n".join(problems) or "이상 없음")
    sys.exit(1 if problems else 0)
