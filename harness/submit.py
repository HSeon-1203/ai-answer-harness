"""8단계. 판정 AI 가 낸 제안을 받는 문. 판정이 옳은지가 아니라, 하기로 한 확인을 다 했는지를 본다.

하나라도 걸리면 받지 않는다. 같은 AI 를 다시 부르거나 손으로 고쳐 통과시키지 않고, 걸린 이유와 함께 사람에게 넘긴다.
"""
VERDICTS = {"정답", "정답+위반", "오류", "판단보류"}
NEED = {"일치", "불일치", "해당없음", "미확인"}
SAID = {"맞음", "틀림", "대상 아님", "확인 못 함"}
CAUSES = {"에이전트", "검산", "데이터"}
KINDS = ["읽기", "누락", "양식", "인용", "모순", "점검표"]


def unread(total, ranges):
    """받은 줄을 실행 기록에서 세어, 못 받은 줄을 돌려준다."""
    got = set()
    for first, last in ranges:
        got.update(range(first, last + 1))
    return [n for n in range(1, total + 1) if n not in got]


def inspect(proposal, checklist, compared, sources, reads):
    """걸린 것의 목록 [(종류, 내용)]. 비어 있으면 통과."""
    bad, lists = [], checklist["lists"]
    for name, (total, ranges) in reads.items():
        left = unread(total, ranges)
        if left:
            bad.append(("읽기", f"{name} {total:,}줄 가운데 {len(left):,}줄을 받지 않았다"))

    for letter, field, allowed in (("Q", "requirements", NEED), ("B", "sentences", SAID)):
        given = proposal.get(field) or {}
        for i in lists[letter]:
            if i not in given:
                bad.append(("누락", f"{i} 에 답하지 않았다"))
            elif given[i] not in allowed:
                bad.append(("양식", f"{i} 의 답 「{given[i]}」은 정한 값이 아니다"))
        bad += [("점검표", f"점검표에 없는 번호 {i}") for i in given if i not in lists[letter]]
    for letter, field in (("S", "sql"), ("R", "rules")):
        part = proposal.get(field) or {}
        if part.get("result") not in NEED or not part.get("basis"):
            bad.append(("누락", f"{field} 의 결론이나 근거가 비었다"))
        bad += [("점검표", f"점검표에 없는 번호 {i}") for i in [*part.get("basis", []), *part.get("exceptions", {})] if i not in lists[letter]]
    if proposal.get("checklist") != checklist["fingerprint"]:
        bad.append(("점검표", "판정하는 동안 점검표가 바뀌었다"))

    verdict, cause = proposal.get("verdict"), proposal.get("cause")
    if verdict not in VERDICTS:
        bad.append(("양식", f"판정 「{verdict}」은 정한 값이 아니다"))
    if verdict == "오류" and not proposal.get("error_kind"):
        bad.append(("양식", "오류인데 어떤 오류인지 적지 않았다"))
    if cause is not None and cause not in CAUSES:
        bad.append(("양식", f"차이의 원인 「{cause}」은 정한 값이 아니다"))

    if not proposal.get("quotes"):
        bad.append(("인용", "근거로 든 원문이 없다"))
    for q in proposal.get("quotes", []):
        if q["text"] not in sources.get(q["from"], ""):
            bad.append(("인용", f"{q['from']} 원문에 없는 글: 「{q['text']}」"))

    if verdict in {"정답", "정답+위반"}:
        if compared["status"] != "일치" and cause not in {"검산", "데이터"}:
            bad.append(("모순", f"값 비교가 {compared['status']}인데 이유 없이 {verdict}이라고 했다"))
        if set((proposal.get("requirements") or {}).values()) & {"불일치", "미확인"}:
            bad.append(("모순", f"못 지킨 요구가 있는데 {verdict}이라고 했다"))
        if "틀림" in (proposal.get("sentences") or {}).values():
            bad.append(("모순", f"틀린 문장이 있는데 {verdict}이라고 했다"))
    return bad
