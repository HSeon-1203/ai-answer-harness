"""10단계. 판정 기록. 고치거나 지우지 않고 뒤에 더한다. AI 의 제안과 사람의 결정이 둘 다 남는다."""


def add(ledger, case, by, verdict, reason, at):
    """사람이 정한 것만 최종이 된다. AI 의 행은 제안으로 남는다."""
    if by == "사람" and not reason:
        raise ValueError("사람의 결정에는 이유를 남긴다")
    return [*ledger, {"case": case, "by": by, "verdict": verdict, "reason": reason, "at": at}]


def final(ledger):
    """건마다 사람의 마지막 결정. 다시 채점해도 한 번만 세어진다."""
    last = {}
    for row in ledger:
        if row["by"] == "사람":
            last[row["case"]] = row
    return last
