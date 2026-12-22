"""9단계. 판정 AI 가 요청한 조회를 코드가 대신 돌린다. AI 에게는 조회 권한이 없다."""
import sqlglot
from sqlglot import exp

from harness.db import TABLES, ask


def refuse(sql):
    """돌리지 않을 이유. 없으면 None. 읽기만 하는 한 문장이고, 정리한 테이블만 볼 때 돌린다."""
    try:
        found = [s for s in sqlglot.parse(sql) if s]
    except sqlglot.errors.ParseError:
        return "읽을 수 없는 문장이다"
    if len(found) != 1:
        return "한 문장이 아니다"
    if not isinstance(found[0], exp.Query):
        return "읽기만 하는 조회가 아니다"
    named = {c.alias for c in found[0].find_all(exp.CTE)}
    others = {t.name or t.sql() for t in found[0].find_all(exp.Table)} - named - set(TABLES)
    return f"볼 수 없는 자료다: {', '.join(sorted(others))}" if others else None


def recheck(con, request):
    why = refuse(request["sql"])
    return {**request, "refused": why, "result": None if why else ask(con, request["sql"])}
