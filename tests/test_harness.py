"""AI 를 부르지 않고 확인하는 것들. 잡아야 할 것을 일부러 넣어 정말 잡는지 본다."""
import copy
import json
import os
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

import duckdb
import pytest
import yaml

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from datacheck.check import check as datacheck  # noqa: E402
from harness import checklist, compare, guard, ledger, prepare, recheck, selfcheck, submit  # noqa: E402

CASES = {p.stem[2:]: yaml.safe_load(p.read_text(encoding="utf-8")) for p in (ROOT / "cases").glob("*.yaml")}
ONE = {"cols": ["기간", "가입률"], "rows": [["평소", 64.1], ["이벤트", 49.1]]}


# 차단 장치 ─────────────────────────────────────────
@pytest.fixture
def runs(tmp_path):
    for name in ("blind", "basis", "check", "answer"):
        (tmp_path / "a" / name).mkdir(parents=True)
    (tmp_path / "a/answer/agent.json").write_text("{}")
    return tmp_path


@pytest.mark.parametrize("tool, target, ok", [
    ("Read", "a/blind/pack.md", True), ("Read", "a/basis/definition.yaml", True), ("Grep", "a/check", True), ("Write", "a/check/check.sql", True),
    ("Read", "a/answer/agent.json", False), ("Read", "a/blind/../answer/agent.json", False), ("Read", "b/blind/pack.md", False),
    ("Grep", "a", False), ("Write", "a/blind/pack.md", False), ("Write", "a/basis/definition.yaml", False), ("WebFetch", "a/blind/pack.md", False)])
def test_guard(runs, tool, target, ok):
    assert guard.decide("a", tool, str(runs / target), runs)[0] is ok


@pytest.mark.parametrize("command, ok", [
    ("python -m harness.selfcheck a", True), ("python -m harness.selfcheck b", False), ("python -m harness.selfcheck a; cat runs/a/answer/agent.json", False),
    ("git log -p", False), ("", False)])
def test_guard_commands(runs, command, ok):
    assert guard.decide("a", "Bash", command, runs)[0] is ok


@pytest.mark.parametrize("case", ["", "../a", "a/answer"])
def test_guard_needs_a_case(runs, case):
    assert not guard.decide(case, "Read", str(runs / "a/blind/pack.md"), runs)[0]


def test_guard_follows_links(runs):
    link = runs / "a/blind/link.json"
    try:
        link.symlink_to(runs / "a/answer/agent.json")
    except OSError:
        pytest.skip("이 컴퓨터에서는 링크를 만들 권한이 없다")
    assert not guard.decide("a", "Read", str(link), runs)[0]


@pytest.mark.parametrize("body, code", [
    ({"tool_name": "Read", "tool_input": {"file_path": "runs/a/blind/pack.md"}}, 0),
    ({"tool_name": "Read", "tool_input": {"file_path": "runs/a/answer/agent.json"}}, 2),
    ({"tool_name": "Glob", "tool_input": {"path": "runs/a/blind", "pattern": "*.md"}}, 0),
    ({"tool_name": "Glob", "tool_input": {"path": "runs/a/blind", "pattern": "../answer/*"}}, 2),
    ({"tool_name": "Read", "tool_input": {}}, 2), ({}, 2), ("깨진 글", 2)])
def test_guard_as_a_hook(body, code):
    """훅으로 불릴 때의 종료 코드. 오류가 나도 2(막음)여야 한다."""
    text = body if isinstance(body, str) else json.dumps(body)
    p = subprocess.run([sys.executable, str(ROOT / "harness/guard.py")], input=text.encode("utf-8"), capture_output=True, env={**os.environ, "CHECK_CASE": "a"})
    assert p.returncode == code


# 정의 고정과 답 가리기 ──────────────────────────────
def test_definition_is_the_one_in_use_when_asked():
    assert prepare.definition_at(datetime(2025, 5, 13, 8, 59)).stem == "2025-03-03_0000"
    assert prepare.definition_at(datetime(2025, 5, 13, 9, 0)).stem == "2025-05-13_0900"
    with pytest.raises(LookupError):
        prepare.definition_at(datetime(2025, 3, 2))


@pytest.mark.parametrize("name", CASES)
def test_blind_pack_has_no_answer(name):
    case = CASES[name]
    pack = prepare.blind_pack(case, prepare.definition_at(case["asked_at"]).read_text(encoding="utf-8"))
    for line in case["agent"]["sql"].splitlines():
        if len(line.strip()) > 25:
            assert line.strip() not in pack
    for sentence in checklist.sentences(case["agent"]["answer"]):
        assert sentence not in pack


def test_stops_when_the_definition_changes(tmp_path):
    ready = prepare.prepare(CASES["pass"], ONE, tmp_path)
    assert prepare.still_pinned(ready)
    (ready["run"] / "basis/definition.yaml").write_text("바뀜", encoding="utf-8")
    with pytest.raises(RuntimeError):
        prepare.still_pinned(ready)


# 자기 점검 ─────────────────────────────────────────
@pytest.mark.parametrize("sql, found", [
    ("SELECT a AS 가입률 FROM t WHERE d >= '2025-03-24'", 0), ("SELECT a AS 비율 FROM t WHERE d >= '2025-03-24'", 1),
    ("SELECT ROUND(a, 1) AS 가입률 FROM t WHERE d >= '2025-03-24'", 1), ("SELECT a AS 가입률 FROM t WHERE d >= CURRENT_DATE", 2)])
def test_selfcheck(sql, found):
    assert len(selfcheck.selfcheck({"period": "2025-03-24 ~"}, sql, ["가입률"])) == found


# 비교 ─────────────────────────────────────────────
@pytest.mark.parametrize("rows, status, different", [
    ([["이벤트", 49.07], ["평소", 64.13]], "일치", 0),           # 순서가 달라도, 보여 준 자릿수까지 같으면 일치
    ([["이벤트", 64.29], ["평소", 64.13]], "불일치", 1),
    ([["이벤트", 49.05], ["평소", 64.049]], "불일치", 1),        # 49.05 는 올려서 49.1, 64.049 는 64.0
    ([["평소", 64.13], ["이벤트", 49.07], ["기타", 1]], "불일치", 0),
    ([["평소 기간", 64.13], ["행사", 49.07]], "미완료", 0)])      # 짝을 하나도 못 지으면 일치로 세지 않는다
def test_compare(rows, status, different):
    got = compare.compare(ONE, {"cols": ONE["cols"], "rows": rows}, ["기간"])
    assert (got["status"], got["different"]) == (status, different)


def test_compare_cannot_pair():
    assert compare.compare(ONE, {"cols": ["기간"], "rows": [["평소"]]}, ["기간"])["status"] == "미완료"
    twice = {"cols": ONE["cols"], "rows": [["평소", 64.1], ["평소", 64.1]]}
    assert compare.compare(ONE, twice, ["기간"])["status"] == "미완료"


def test_empty_is_not_zero():
    blank = {"cols": ["기간", "가입률"], "rows": [["평소", None]]}
    assert compare.compare(blank, {"cols": blank["cols"], "rows": [["평소", 0]]}, ["기간"])["status"] == "불일치"


def test_notices_data_changed_after_the_question():
    con = duckdb.connect()
    con.execute("CREATE TABLE t AS SELECT 1 AS a")
    stored = {"cols": ["a"], "rows": [[1]]}
    assert compare.asked_again(con, "SELECT a FROM t", stored)["unchanged"]
    con.execute("UPDATE t SET a = 2")
    assert not compare.asked_again(con, "SELECT a FROM t", stored)["unchanged"]


# 점검표와 제출 검사 ─────────────────────────────────
def test_comments_are_not_conditions():
    parts = checklist.sql_parts("SELECT COUNT(*) FROM t WHERE a = 1 -- AND b = 2\n AND c = 3")
    assert ("조건", "a = 1") in parts and ("조건", "c = 3") in parts and not any("b = 2" in p for _, p in parts)


def good():
    case = copy.deepcopy(CASES["pass"])
    text = prepare.definition_at(case["asked_at"]).read_text(encoding="utf-8")
    lists = checklist.build(case, text)
    sources = {"SQL": case["agent"]["sql"], "답": case["agent"]["answer"], "정의": text, "질문": case["question"]}
    return {**case["judge"], "checklist": lists["fingerprint"]}, lists, {"status": "일치"}, sources, {"검산 자료": (100, [(1, 60), (61, 100)])}


def test_submit_passes_a_complete_proposal():
    assert submit.inspect(*good()) == []


@pytest.mark.parametrize("kind, change", [
    ("읽기", lambda a: a[4].update({"검산 자료": (100, [(1, 60), (71, 100)])})),
    ("누락", lambda a: a[0]["sentences"].pop("B02")), ("누락", lambda a: a[0]["rules"].update(basis=[])),
    ("양식", lambda a: a[0]["requirements"].update(Q01="아마 맞음")), ("양식", lambda a: a[0].update(verdict="대체로 맞음")),
    ("인용", lambda a: a[0]["quotes"].append({"from": "답", "text": "세 게임 모두 같습니다."})), ("인용", lambda a: a[0].update(quotes=[])),
    ("모순", lambda a: a[2].update(status="불일치")), ("모순", lambda a: a[2].update(status="미완료")),
    ("모순", lambda a: a[0]["sentences"].update(B01="틀림")), ("모순", lambda a: a[0]["requirements"].update(Q01="미확인")),
    ("점검표", lambda a: a[0]["sentences"].update(B99="맞음")), ("점검표", lambda a: a[0].update(checklist="다른 지문"))])
def test_submit_catches(kind, change):
    args = good()
    change(args)
    assert {k for k, _ in submit.inspect(*args)} == {kind}


# 재확인과 기록 ─────────────────────────────────────
@pytest.mark.parametrize("sql, ok", [
    ("SELECT COUNT(*) FROM install", True), ("WITH a AS (SELECT 1 AS x FROM signup) SELECT * FROM a", True),
    ("DELETE FROM install", False), ("SELECT 1 FROM install; DROP TABLE install", False), ("SELECT * FROM raw_logins", False),
    ("SELECT * FROM read_csv('secret.csv')", False), ("CREATE TABLE x AS SELECT * FROM install", False), ("COPY install TO 'out.csv'", False), ("이건 SQL 이 아니다 (", False)])
def test_recheck_runs_only_reads(sql, ok):
    assert (recheck.refuse(sql) is None) is ok


def test_only_people_decide():
    book = ledger.add([], "a", "AI", "오류", "", 1)
    assert ledger.final(book) == {}
    book = ledger.add(ledger.add(book, "a", "사람", "오류", "처음 본 것", 2), "a", "사람", "정답", "기준을 찾음", 3)
    assert len(book) == 3 and ledger.final(book)["a"]["verdict"] == "정답"
    with pytest.raises(ValueError):
        ledger.add(book, "a", "사람", "정답", "", 4)


# 데이터 점검 ───────────────────────────────────────
def look(copy_sql, changed=None):
    con = duckdb.connect()
    con.execute("""CREATE TABLE "원본_가입" AS SELECT d || g || n AS id, g AS game_id, DATE '2025-05-01' + CAST(d AS INT) AS day
                   FROM range(11) a(d), (VALUES ('A'), ('B')) b(g), range(5) c(n)""")
    con.execute('CREATE TABLE "사본_가입" AS SELECT * FROM "원본_가입"')
    if copy_sql:
        con.execute(copy_sql)
    found, _ = datacheck(con, ["가입"], changed or {}, datetime(2025, 5, 12, 7), date(2025, 5, 11))
    return {(f["layer"], f["state"]) for f in found}


@pytest.mark.parametrize("sql, changed, want", [
    (None, None, set()),
    ("""DELETE FROM "사본_가입" WHERE id = '0A0'""", None, {("1층", "차이")}),
    ("""INSERT INTO "원본_가입" VALUES ('x', 'TEST', '2025-05-01')""", None, {("1층", "범위 밖")}),
    ("""UPDATE "사본_가입" SET id = '9A0' WHERE id = '9A1'""", None, {("2층", "차이")}),
    ("""DELETE FROM "사본_가입" WHERE id = '10A0'""", {("가입", date(2025, 5, 11)): datetime(2025, 5, 12, 9)}, {("1층", "기다림"), ("2층", "기다림")})])
def test_datacheck(sql, changed, want):
    assert look(sql, changed) == want
