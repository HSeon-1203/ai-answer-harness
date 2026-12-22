"""가상 로그를 읽어 테이블 4개로 정리하고, 조회를 실행한다."""
from pathlib import Path

import duckdb

ROOT = Path(__file__).parents[1]
RAW = ["raw_installs", "raw_step_logs", "raw_signups", "raw_logins", "games", "step_master", "campaigns"]
TABLES = ["install", "reach_base", "step_reach", "signup"]


def connect():
    con = duckdb.connect()
    for name in RAW:
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_csv('{(ROOT / 'data/raw' / name).as_posix()}.csv')")
    for file in sorted((ROOT / "sql").glob("*.sql")):
        con.execute(file.read_text(encoding="utf-8"))
    return con


def ask(con, sql):
    cur = con.execute(sql)
    return {"cols": [c[0] for c in cur.description], "rows": [list(r) for r in cur.fetchall()]}
