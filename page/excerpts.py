"""구조도의 상자를 누르면 보여 줄 코드. 저장소 파일에서 그대로 뽑아, 화면과 실제 코드가 어긋나지 않게 한다."""
import ast
from pathlib import Path

ROOT = Path(__file__).parents[1]

# 상자: (파일, 함수 이름들 또는 (첫 줄, 끝 줄의 글), 눈여겨볼 줄, 설명)
SHOW = {
    "cases": ("cases/1_caught.yaml", ("question:", "  answer:"), ["  answer:"], "질문 한 건에 남는 기록입니다. 질문, 에이전트가 쓴 SQL, 사용자에게 나간 답이 들어 있습니다."),
    "prepare": ("harness/prepare.py", ["definition_at", "still_pinned"], ["<= asked_at", "raise LookupError", "raise RuntimeError"], "질문한 시각에 쓰이던 정의를 고릅니다. 맞는 것이 없거나 도중에 바뀌면 멈춥니다."),
    "answer": ("harness/prepare.py", ["prepare"], ["answer/agent.json"], "에이전트의 SQL, 결과, 답은 검산 자료와 다른 자리에 따로 둡니다."),
    "pack": ("harness/prepare.py", ["blind_pack"], ["# 낼 칸", "# 질문 당시의 정의"], "검산 AI가 받는 글의 전부입니다. 칸 이름은 있지만 SQL, 값, 답 문장은 없습니다."),
    "guard": ("harness/guard.py", ["decide", "main"], ["에이전트의 답이 든 자리다", "except Exception", "return 2"], "도구를 쓰기 직전에 실행됩니다. 허용한 자리가 아니면 막고, 이 장치가 오류로 멈춰도 막습니다."),
    "checker": (".claude/agents/blind-checker.md", ("---", None), ["tools:", "command:", "열리지 않는다"], "검산 AI의 역할입니다. 쓸 수 있는 도구를 정하고, 모든 도구 앞에 차단 장치를 겁니다."),
    "selfcheck": ("harness/selfcheck.py", ["selfcheck"], ["미리 반올림", "SQL 에 없다"], "검산 SQL의 모양을 봅니다. 해석에 적은 날짜가 SQL에도 있는지까지 맞춰 봅니다."),
    "compare": ("harness/compare.py", ["same", "compare"], ["ROUND_HALF_UP) == a", "비교한 칸이 하나도 없다", '"불일치" if'], "보여 준 자릿수로 반올림해 칸마다 맞댑니다. 짝을 짓지 못한 것은 일치로 세지 않습니다."),
    "again": ("harness/compare.py", ["asked_again"], ["unchanged"], "에이전트의 SQL을 지금 다시 돌려, 질문한 뒤에 데이터가 바뀌었는지 봅니다."),
    "checklist": ("harness/checklist.py", ["sql_parts", "build"], ["flatten()", "fingerprint(json"], "SQL을 구문으로 읽어 조건과 계산을 뽑고, 질문의 요구와 답의 문장까지 번호를 붙입니다."),
    "judge": (".claude/agents/judge.md", ("---", None), ["tools:", "직접 조회하지 않는다"], "판정 AI의 역할입니다. 읽는 도구만 있어 조회하거나 고칠 수 없습니다."),
    "submit": ("harness/submit.py", ["inspect"], ["에 답하지 않았다", "원문에 없는 글", "이유 없이"], "제안을 받는 문입니다. 빈칸, 없는 인용, 앞뒤가 안 맞는 결론을 찾습니다."),
    "recheck": ("harness/recheck.py", ["refuse", "recheck"], ["한 문장이 아니다", "읽기만 하는 조회가 아니다"], "요청받은 조회가 읽기만 하는 한 문장인지 보고, 맞을 때만 대신 돌립니다."),
    "human": ("cases/4_changed.yaml", ("followup:", None), ["  verdict:", "  reason:"], "사람이 바꾼 건의 기록입니다. 재확인 의견을 읽고, 결정과 이유를 남깁니다."),
    "ledger": ("harness/ledger.py", ["add", "final"], ["이유를 남긴다", '== "사람":'], "고치거나 지우지 않고 뒤에 더합니다. 최종으로 세는 것은 사람의 마지막 결정뿐입니다."),
}


def cut(file, what):
    text = (ROOT / file).read_text(encoding="utf-8")
    if isinstance(what, list):
        found = {n.name: ast.get_source_segment(text, n) for n in ast.parse(text).body if isinstance(n, ast.FunctionDef)}
        return "\n\n\n".join(found[name] for name in what)
    lines = text.splitlines()
    first = next(i for i, line in enumerate(lines) if line.startswith(what[0]))
    last = len(lines) if what[1] is None else next(i for i, line in enumerate(lines) if i > first and line.startswith(what[1])) + 1
    return "\n".join(lines[first:last])


def excerpts():
    out = {}
    for key, (file, what, hot, why) in SHOW.items():
        lines = cut(file, what).splitlines()
        marked = [i for i, line in enumerate(lines) if any(h in line for h in hot)]
        for h in hot:
            assert any(h in line for line in lines), f"{file}: 짚을 줄이 없다 {h}"
        out[key] = {"file": file, "names": what if isinstance(what, list) else [], "lines": lines, "hot": marked, "why": why}
    return out
