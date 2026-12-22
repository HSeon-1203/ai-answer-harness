"""2단계. 질문 당시의 정의를 사본으로 고정하고, 검산 AI 에게 줄 자료에서 에이전트의 답을 뺀다.

runs/<건>/basis/    질문 당시 정의의 사본
runs/<건>/blind/    검산 AI 가 읽는 자료 한 장(pack.md)
runs/<건>/check/    검산 AI 가 쓰는 자리
runs/<건>/answer/   에이전트의 SQL · 결과 · 답. 검산이 끝날 때까지 열리지 않는다
"""
import hashlib
import json
import shutil
from datetime import datetime

from harness.db import ROOT

RULES = """질문과 정의만 보고 해석을 먼저 적은 뒤 SQL을 쓴다.
두 가지로 읽히는 곳은 적어 두고, 이어받은 조건은 어디에서 왔는지 적는다.
칸 이름은 아래에 적힌 그대로 쓴다. 값은 반올림하지 않는다.
실행하는 날에 따라 달라지는 함수(CURRENT_DATE)는 쓰지 않는다."""


def fingerprint(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def definition_at(asked_at, folder=ROOT / "semantic"):
    """질문한 시각에 쓰이던 정의. 맞는 것이 없으면 비슷한 것을 대신 쓰지 않고 멈춘다."""
    found = None
    for file in sorted(folder.glob("*.yaml")):
        if datetime.strptime(file.stem, "%Y-%m-%d_%H%M") <= asked_at:
            found = file
    if not found:
        raise LookupError(f"{asked_at} 에 쓰이던 정의가 없다")
    return found


def blind_pack(case, definition):
    """검산 AI 가 받는 전부. 칸 이름은 주지만 SQL · 값 · 답 문장은 주지 않는다."""
    before = "\n".join(f"- {t}" for t in case.get("before", [])) or "- 없음"
    return (f"# 검산할 질문\n{case['question']}\n\n질문한 시각: {case['asked_at']}\n\n# 앞선 대화\n{before}\n\n"
            f"# 낼 칸\n{', '.join(case['columns'])}\n\n# 검산 규칙\n{RULES}\n\n# 질문 당시의 정의\n{definition}")


def prepare(case, stored, runs=ROOT / "runs"):
    run = runs / case["id"]
    shutil.rmtree(run, ignore_errors=True)
    for name in ("basis", "blind", "check", "answer"):
        (run / name).mkdir(parents=True, exist_ok=True)
    source = definition_at(case["asked_at"])
    text = source.read_text(encoding="utf-8")
    pack = blind_pack(case, text)
    (run / "basis/definition.yaml").write_text(text, encoding="utf-8", newline="\n")
    (run / "blind/pack.md").write_text(pack, encoding="utf-8", newline="\n")
    (run / "answer/agent.json").write_text(json.dumps(
        {"sql": case["agent"]["sql"], "result": stored, "answer": case["agent"]["answer"]}, ensure_ascii=False, default=str), encoding="utf-8")
    return {"run": run, "definition": text, "version": source.stem, "fingerprint": fingerprint(text), "pack": pack}


def still_pinned(ready):
    """뒤 단계가 사본을 읽기 전에 부른다. 채점 도중에 기준이 바뀌면 멈춘다."""
    now = fingerprint((ready["run"] / "basis/definition.yaml").read_text(encoding="utf-8"))
    if now != ready["fingerprint"]:
        raise RuntimeError("채점 도중에 정의 사본이 바뀌었다")
    return True
