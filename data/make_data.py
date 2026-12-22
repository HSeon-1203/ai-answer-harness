"""가상 모바일 게임 3개의 로그를 만든다. 실제 게임 · 회사 · 수치와 관계없다.

일부러 넣은 일
  게임 A  4/7 ~ 4/20   안드로이드 다운로드가 느려져 끝까지 못 받는 설치가 는다
  게임 B  4/21 ~ 5/11  이벤트로 예전 유저가 다시 설치한다 · 단계 로그는 3/24 부터만 있다
  게임 C  4/14 하루    영상 광고로 설치가 몰린다. 바로 가입하지 않고 며칠 뒤에 하는 사람이 많다
일부러 넣은 흠
  같은 로그가 두 번 남음 · 시각은 UTC · 설치 기록이 앱 실행보다 몇 초 늦게 찍힘 · 이름이 등록되지 않은 캠페인
"""
import csv
from pathlib import Path

import numpy as np

SEED = 1
RAW = Path(__file__).parent / "raw"
KST = np.timedelta64(9, "h")
FIRST_DAY, DAYS = np.datetime64("2025-03-03T00:00:00"), 70
LOG_END = FIRST_DAY + np.timedelta64(DAYS, "D")      # 5/12 0시까지 모은 로그
D = np.datetime64

GAMES = [("A", "게임 A", "전략", "2025-03-03", "2025-05-12 00:00:00"),
         ("B", "게임 B", "슈팅", "2025-03-24", "2025-05-12 00:00:00"),
         ("C", "게임 C", "퍼즐", "2025-03-03", "2025-05-12 00:00:00")]

OPEN, SHOWN, ALLOWED, DL_START, DL_DONE, LOGIN_UI, LOGIN, LOBBY, TUT_START, TUT_DONE = 10, 15, 16, 20, 30, 40, 45, 60, 70, 80
NAME = {OPEN: "앱 실행", SHOWN: "추적 동의 창", ALLOWED: "추적 허용", DL_START: "다운로드 시작", DL_DONE: "다운로드 완료",
        LOGIN_UI: "로그인 화면", LOGIN: "로그인 완료", LOBBY: "로비 진입", TUT_START: "튜토리얼 시작", TUT_DONE: "튜토리얼 완료"}
# 게임 A 는 다운로드를 먼저 하고, B 와 C 는 로그인을 먼저 한다
MAIN = {"A": [OPEN, DL_START, DL_DONE, LOGIN_UI, LOGIN, LOBBY],
        "B": [OPEN, LOGIN_UI, LOGIN, DL_START, DL_DONE, LOBBY],
        "C": [OPEN, LOGIN_UI, LOGIN, DL_START, DL_DONE, LOBBY]}
PASS = {"A": {OPEN: .95, DL_START: .97, DL_DONE: .94, LOGIN_UI: .985, LOBBY: .97},
        "B": {OPEN: .95, LOGIN_UI: .97, DL_START: .96, DL_DONE: .90, LOBBY: .98},
        "C": {OPEN: .96, LOGIN_UI: .98, DL_START: .97, DL_DONE: .96, LOBBY: .98}}
ALLOW = {"A": .36, "B": .43, "C": .31}
SECONDS = {OPEN: (45, 1.3), LOGIN_UI: (10, .6), DL_START: (8, .6), DL_DONE: (85, .7), LOBBY: (14, .5)}

PER_DAY = {"A": 300, "B": 240, "C": 200}
BACK_PER_DAY = {"A": 15, "B": 12, "C": 9}
# 캠페인: (번호, 이름, 매체, 게임, 광고 설치 중 비중, 가입까지 갈 확률)
CAMPAIGNS = [("K101", "A 검색 상시", "검색", "A", .55, .80), ("K102", "A 영상 봄", "영상", "A", .45, .62),
             ("K201", "B 검색 상시", "검색", "B", .50, .78), ("K202", "B 배너 상시", "배너", "B", .35, .70),
             ("K299", None, None, "B", .15, .74),           # 사전에 이름이 없다
             ("K301", "C 검색 상시", "검색", "C", .60, .79), ("K302", "C 배너 상시", "배너", "C", .40, .71),
             ("K303", "C 영상 하루", "영상", "C", .0, .66)]
COUNTRIES, COUNTRY_P = ["KR", "US", "JP", "TW"], [.40, .25, .20, .15]


def make(seed=SEED):
    rng = np.random.default_rng(seed)
    installs, logs, signups, logins, old = [], [], [], [], {}

    past = FIRST_DAY - np.timedelta64(400, "D")
    for g in "ABC":
        ids = []
        for s in np.sort(rng.integers(0, 370 * 86400, 5000)):
            ids.append(f"U{len(signups):06d}")
            signups.append((ids[-1], g, f"OLD{len(signups):06d}", past + np.timedelta64(int(s), "s")))
        old[g] = iter(rng.permutation(ids))

    def after(t, median, spread):
        return t + np.timedelta64(int(rng.lognormal(np.log(median), spread)) + 1, "s")

    for d in range(DAYS):
        day = FIRST_DAY + np.timedelta64(d, "D")
        for g in "ABC":
            slow = g == "A" and D("2025-04-07") <= day < D("2025-04-21")
            comeback = g == "B" and day >= D("2025-04-21")
            burst = g == "C" and day == D("2025-04-14")
            logged = day >= D(GAMES["ABC".index(g)][3])
            ads = [c for c in CAMPAIGNS if c[3] == g]
            people = ["new"] * rng.poisson(PER_DAY[g]) + ["back"] * rng.poisson(95 if comeback else BACK_PER_DAY[g])
            people += ["burst"] * (rng.poisson(1700) if burst else 0)
            for who in people:
                install = f"I{len(installs):06d}"
                t0 = t = day + np.timedelta64(int(rng.integers(0, 86400)), "s")
                os = "android" if rng.random() < .6 else "ios"
                country = COUNTRIES[rng.choice(4, p=COUNTRY_P)]
                if who == "burst":
                    ad = CAMPAIGNS[-1]
                elif rng.random() < (.80 if who == "back" else .45):
                    ad = None
                else:
                    ad = ads[rng.choice(len(ads), p=[c[4] for c in ads])]
                installs.append((install, g, os, country, ad[0] if ad else "", t0))

                def step(code, at):
                    if not logged:
                        return
                    logs.append((install, code, at))
                    if rng.random() < .01:
                        logs.append((install, code, at + np.timedelta64(int(rng.integers(0, 5)), "s")))

                slow_here = slow and os == "android"
                for code in MAIN[g]:
                    if code != LOGIN:
                        p = .71 if code == DL_DONE and slow_here else PASS[g][code]
                        if rng.random() > p:
                            break
                        if code == OPEN and rng.random() < .005:
                            t = t0 - np.timedelta64(int(rng.integers(1, 20)), "s")
                        else:
                            m, s = SECONDS[code]
                            t = after(t, 260 if code == DL_DONE and slow_here else m, s)
                        step(code, t)
                        if code == OPEN and os == "ios" and rng.random() < .96:
                            a = after(t, 3, .4)
                            step(SHOWN, a)
                            if rng.random() < ALLOW[g]:
                                step(ALLOWED, after(a, 4, .5))
                        continue

                    roll = rng.random()
                    if who == "back" and roll < .88:         # 예전 계정으로 로그인
                        t = after(t, 25, .8)
                        logins.append((str(next(old[g])), g, install, t))
                        step(LOGIN, t)
                        continue
                    if roll > (.92 if who == "back" else ad[5] if ad else .83):
                        break                                # 로그인 화면에서 떠남
                    late = rng.random() < (.45 if who == "burst" else .12)
                    t = after(t, 26 * 3600, .8) if late else after(t, 45, .9)
                    step(LOGIN, t)
                    many = rng.random() < {"A": .012, "B": .008, "C": .035}[g]
                    when = t
                    for _ in range(int(rng.integers(2, 5)) if many else 1):
                        account = f"U{len(signups):06d}"
                        signups.append((account, g, install, when))
                        logins.append((account, g, install, when + np.timedelta64(1, "s")))
                        when = after(when, 900, .8)
                else:
                    if g == "C" and rng.random() < .95:      # 게임 C 만 튜토리얼 로그를 남긴다
                        t = after(t, 20, .5); step(TUT_START, t)
                        if rng.random() < .73:
                            step(TUT_DONE, after(t, 240, .5))

    cut = lambda rows: sorted((r for r in rows if r[-1] < LOG_END), key=lambda r: (r[-1], r[0]))
    master = [(g, "main", i, c, NAME[c], "all") for g in "ABC" for i, c in enumerate(MAIN[g], 1)]
    master += [(g, "tracking", i, c, NAME[c], "ios") for g in "ABC" for i, c in enumerate((SHOWN, ALLOWED), 1)]
    master += [("C", "tutorial", i, c, NAME[c], "all") for i, c in enumerate((TUT_START, TUT_DONE), 1)]
    return {
        "raw_installs": (["install_id", "game_id", "os", "country", "campaign_id", "installed_at"], installs),
        "raw_step_logs": (["install_id", "step_code", "logged_at"], cut(logs)),
        "raw_signups": (["account_id", "game_id", "install_id", "signed_up_at"], cut(signups)),
        "raw_logins": (["account_id", "game_id", "install_id", "logged_in_at"], cut(logins)),
        "campaigns": (["campaign_id", "campaign_name", "media"], [c[:3] for c in CAMPAIGNS if c[1]]),
        "games": (["game_id", "game_name", "genre", "step_log_from", "collected_until"], GAMES),
        "step_master": (["game_id", "line", "step_order", "step_code", "step_name", "os_scope"], master),
    }


def main():
    RAW.mkdir(exist_ok=True)
    for name, (header, rows) in make().items():
        with open(RAW / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(header)
            for r in rows:
                w.writerow([str(v - KST).replace("T", " ") if isinstance(v, np.datetime64) else v for v in r])
        print(f"  {name:<14}{len(rows):>9,}행")


if __name__ == "__main__":
    main()
