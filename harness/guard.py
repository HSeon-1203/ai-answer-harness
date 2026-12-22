"""3단계. 검산 AI 가 도구를 쓰기 직전에 먼저 실행되는 차단 장치.

금지할 것을 나열하지 않고 허용할 것만 정한다. 목록에 없으면 막고, 이 장치가 오류로 멈춰도 막는다.
Claude Code 의 PreToolUse 훅 형식을 따른다. 요청은 표준 입력의 JSON 으로 오고, 종료 코드 2 면 그 요청은 실행되지 않는다.
담당한 건은 환경변수 CHECK_CASE 로 정한다. 검산 AI 는 이 값을 바꿀 수 없다.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
READ, WRITE = {"Read", "Grep", "Glob"}, {"Write", "Edit"}


def climbs(given):
    """검색어로 위쪽 폴더를 열려는 요청. 자리는 맞아도 `../answer/*` 같은 패턴이면 밖으로 나간다."""
    return any(".." in str(given.get(k, "")) or Path(str(given.get(k, ""))).is_absolute() for k in ("pattern", "glob"))


def inside(path, folders):
    return any(path == f or f in path.parents for f in folders)


def decide(case, tool, target, runs=ROOT / "runs"):
    """(허용하나, 이유). 경로는 링크를 끝까지 따라간 실제 위치로 본다."""
    if not case or Path(case).name != case:
        return False, "담당한 건이 정해지지 않았다"
    if not isinstance(target, str) or not target.strip():
        return False, "무엇을 열려는지 알 수 없다"
    run = (Path(runs) / case).resolve()
    if tool == "Bash":
        ok = target.strip() == f"python -m harness.selfcheck {case}"
        return ok, "자기 점검" if ok else "허용한 명령이 아니다"
    if tool not in READ | WRITE:
        return False, "쓸 수 없는 도구다"
    path = Path(target)
    path = (path if path.is_absolute() else ROOT / path).resolve()
    if tool in WRITE:
        ok = inside(path, [run / "check"]) and path != run / "check"
        return ok, "자기 작업 자리" if ok else "쓸 수 있는 곳은 자기 작업 자리뿐이다"
    if inside(path, [run / "blind", run / "basis", run / "check"]):
        return True, "검산 자료"
    if inside(path, [run / "answer"]):
        return False, "에이전트의 답이 든 자리다"
    return False, "이 건의 검산 자료가 아니다"


def main():
    try:
        request = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        given = request["tool_input"]
        target = given.get("command") or given.get("file_path") or given.get("path")
        ok, why = decide(os.environ.get("CHECK_CASE", ""), request["tool_name"], target)
        if ok and request["tool_name"] in {"Glob", "Grep"} and climbs(given):
            ok, why = False, "검색어가 자리 밖을 가리킨다"
    except Exception as e:                      # 열린 채로 실패하는 차단 장치는 아무것도 막지 못한다
        ok, why = False, f"요청을 읽지 못했다({type(e).__name__})"
    if not ok:
        sys.stderr.buffer.write(f"막음: {why}\n".encode("utf-8"))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
