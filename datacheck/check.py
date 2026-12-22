"""답이 읽는 데이터가 원본과 같은지 본다. 채점으로는 못 잡는 오류다. 검산도 같은 데이터를 읽어 똑같이 틀리기 때문이다.

1층  모든 날짜의 줄 수. 다른 날만 서비스가 읽는 게임으로 좁혀 다시 센다
2층  최근 9일. 게임마다 줄 수와 서로 다른 번호의 수까지 본다
"""
from datetime import timedelta

SCOPE = ("A", "B", "C")


def counts(con, table, where, by):
    rows = con.execute(f'SELECT {", ".join(by)}, COUNT(*), COUNT(DISTINCT id) FROM "{table}" WHERE {where} GROUP BY ALL').fetchall()
    return {tuple(r[:len(by)]): (r[-2], r[-1]) for r in rows}


def label(same, changed_at, loaded_at):
    """원본이 나중에 고쳐졌으면 다음 적재를 기다린다. 그 밖의 차이만 사람을 부른다."""
    return "같음" if same else "기다림" if changed_at and changed_at > loaded_at else "차이"


def check(con, names, changed, loaded_at, last_day):
    scope = "game_id IN ({})".format(", ".join(f"'{g}'" for g in SCOPE))
    found, seen = [], {"1층": 0, "2층": 0}
    for name in names:
        ours, theirs = (counts(con, f"{side}_{name}", "TRUE", ["day"]) for side in ("사본", "원본"))
        for (day,) in sorted(ours.keys() | theirs.keys()):
            seen["1층"] += 1
            a, b = theirs.get((day,), (0, 0))[0], ours.get((day,), (0, 0))[0]
            if a == b:
                continue
            mine, source = (counts(con, f"{side}_{name}", f"{scope} AND day = DATE '{day}'", ["day"]).get((day,), (0, 0))[0] for side in ("사본", "원본"))
            state = "범위 밖" if mine == source else label(False, changed.get((name, day)), loaded_at)
            found.append({"layer": "1층", "table": name, "day": day, "game": None, "what": "줄 수", "source": a, "copy": b, "state": state})
        recent = f"{scope} AND day > DATE '{last_day - timedelta(days=9)}' AND day <= DATE '{last_day}'"
        ours, theirs = (counts(con, f"{side}_{name}", recent, ["day", "game_id"]) for side in ("사본", "원본"))
        for day, game in sorted(ours.keys() | theirs.keys()):
            for i, what in enumerate(("줄 수", "서로 다른 번호")):
                seen["2층"] += 1
                a, b = theirs.get((day, game), (0, 0))[i], ours.get((day, game), (0, 0))[i]
                if a != b:
                    found.append({"layer": "2층", "table": name, "day": day, "game": game, "what": what, "source": a, "copy": b,
                                  "state": label(False, changed.get((name, day)), loaded_at)})
    return found, seen
