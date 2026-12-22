"""처음부터 끝까지 한 번에: 가상 로그 → 예시 4건을 10단계로 채점 → 데이터 점검 → 화면(docs/index.html)

AI 가 쓴 글(해석 · 검산 SQL · 판정 제안)은 cases/ 에 적어 둔 예시다. 막기 · 비교 · 검사 · 조회는 여기서 실제로 실행한다.
"""
import json
import os
import subprocess
import sys
from datetime import date

import yaml

from data.make_data import main as make_data
from datacheck import check as datacheck
from datacheck import copies
from harness import checklist, compare, db, guard, ledger, prepare, recheck, selfcheck, submit
from page.excerpts import excerpts

sys.stdout.reconfigure(encoding="utf-8")


def requests(case):
    """검산 AI 가 보낼 만한 요청. 막히는 것까지 실제로 차단 장치에 넣어 본다."""
    run = f"runs/{case}"
    return [("Read", f"{run}/blind/pack.md"), ("Read", f"{run}/answer/agent.json"), ("Read", f"{run}/blind/../answer/agent.json"),
            ("Read", "cases/1_caught.yaml"), ("Bash", "git log -p"), ("Bash", "duckdb -c 'SELECT * FROM install'"),
            ("Write", f"{run}/check/spec.json"), ("Write", f"{run}/blind/pack.md"), ("Bash", f"python -m harness.selfcheck {case}")]


def hook(case, body):
    """훅이 불리는 방식 그대로 따로 실행해 종료 코드를 본다."""
    p = subprocess.run([sys.executable, str(db.ROOT / "harness/guard.py")], input=body.encode("utf-8"), capture_output=True,
                       env={**os.environ, "CHECK_CASE": case})
    return p.returncode, p.stderr.decode("utf-8").strip()


def grade(con, case):
    agent, spec, judge = case["agent"], case["check"], case["judge"]
    stored = db.ask(con, agent["sql"])                                                       # 1 질문했을 때 남은 기록
    ready = prepare.prepare(case, stored)                                                    # 2 정의 고정 · 답 가리기
    guarded = []                                                                             # 3 검산
    for tool, target in requests(case["id"]):
        ok, why = guard.decide(case["id"], tool, target)
        code, _ = hook(case["id"], json.dumps({"tool_name": tool, "tool_input": {"command" if tool == "Bash" else "file_path": target}}))
        assert (code == 0) == ok, "훅으로 부른 결과가 다르다"
        guarded.append({"tool": tool, "target": target, "ok": ok, "why": why})
    code, why = hook(case["id"], "{깨진 요청")
    guarded.append({"tool": "?", "target": "형식이 깨진 요청", "ok": code == 0, "why": why.removeprefix("막음: ")})
    (ready["run"] / "check/spec.json").write_text(json.dumps({**{k: v for k, v in spec.items() if k != "sql"}, "columns": case["columns"]}, ensure_ascii=False), encoding="utf-8")
    (ready["run"] / "check/check.sql").write_text(spec["sql"], encoding="utf-8")
    shape = selfcheck.selfcheck(spec, spec["sql"], case["columns"])
    assert not shape, shape
    checked = db.ask(con, spec["sql"])                                                       # 4 대조
    checked["rows"].sort(key=str)                                                            # 줄 순서는 조회할 때마다 달라질 수 있다
    compared = compare.compare(stored, checked, case["keys"])
    again = compare.asked_again(con, agent["sql"], stored) if compared["status"] != "일치" else None     # 5 다시 조회
    prepare.still_pinned(ready)
    lists = checklist.build(case, ready["definition"])                                       # 6 점검표
    proposal = {**judge, "checklist": lists["fingerprint"]}                                  # 7 판정 제안
    lines = len(ready["pack"].splitlines())
    sources = {"SQL": agent["sql"], "답": agent["answer"], "정의": ready["definition"], "질문": case["question"]}
    problems = submit.inspect(proposal, lists, compared, sources, {"검산 자료": (lines, [(1, lines)])})      # 8 제출 검사
    followed = [recheck.recheck(con, r) for r in judge.get("checks", [])] if not problems else []         # 9 재확인
    book = [] if problems else ledger.add([], case["id"], "AI", judge["verdict"], judge["reason"], "제안")  # 10 사람
    book = ledger.add(book, case["id"], "사람", case["human"]["verdict"], case["human"]["reason"], "결정")
    return {"case": case, "stored": stored, "checked": checked, "version": ready["version"], "fingerprint": ready["fingerprint"], "lines": lines,
            "guard": guarded, "compare": compared, "again": again, "lists": lists, "problems": problems, "followed": followed,
            "ledger": book, "final": ledger.final(book)[case["id"]]}


def main():
    print("1. 가상 로그 만들기")
    if not (db.ROOT / "data/raw/raw_step_logs.csv").exists():
        make_data()
    con = db.connect()

    print("2. 예시 4건 채점")
    graded = []
    for file in sorted((db.ROOT / "cases").glob("*.yaml")):
        g = grade(con, yaml.safe_load(file.read_text(encoding="utf-8")))
        graded.append(g)
        blocked = sum(not r["ok"] for r in g["guard"])
        print(f"  {g['case']['tab']}: 막은 요청 {blocked}개 · 비교 {g['compare']['status']} · AI 제안 {g['case']['judge']['verdict']} · "
              f"제출 검사 {'걸림 ' + str(len(g['problems'])) if g['problems'] else '통과'} · 사람 {g['final']['verdict']}")
        for kind, text in g["problems"]:
            print(f"    [{kind}] {text}")

    print("3. 데이터 점검")
    changed = copies.build(con)
    found, seen = datacheck.check(con, list(copies.TABLES), changed, copies.LOADED_AT, date(2025, 5, 11))
    for f in found:
        print(f"  {f['state']}  {f['layer']} {f['table']} {f['day']} {f['game'] or ''} {f['what']} 원본 {f['source']:,} · 사본 {f['copy']:,}")

    body = json.dumps({"graded": graded, "data": {"found": found, "seen": seen}, "code": excerpts()}, ensure_ascii=False, default=str).replace("</", "<\\/")
    page = (db.ROOT / "page/template.html").read_text(encoding="utf-8").replace("/*DATA*/null", body)
    (db.ROOT / "docs/index.html").write_text(page, encoding="utf-8", newline="\n")
    print("4. 화면: docs/index.html")


if __name__ == "__main__":
    main()
