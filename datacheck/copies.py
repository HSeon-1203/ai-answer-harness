"""데이터 점검을 보여 줄 가상의 원본과 서비스 쪽 사본. 사본에 네 가지 일을 일부러 넣는다."""
from datetime import date, datetime

LOADED_AT = datetime(2025, 5, 12, 7, 0)          # 서비스 쪽이 마지막으로 받아 간 시각
TABLES = {"설치": ("raw_installs", "install_id", "installed_at"), "가입": ("raw_signups", "account_id", "signed_up_at")}


def build(con):
    for name, (raw, key, at) in TABLES.items():
        con.execute(f"""CREATE OR REPLACE TABLE "원본_{name}" AS
            SELECT {key} AS id, game_id, CAST({at} + INTERVAL '9 hours' AS DATE) AS day FROM {raw}
            WHERE {at} + INTERVAL '9 hours' >= '2025-03-03'""")
        con.execute(f'CREATE OR REPLACE TABLE "사본_{name}" AS SELECT * FROM "원본_{name}"')
    # 1. 하루치 일부가 빠진 채로 들어옴
    con.execute("""DELETE FROM "사본_가입" WHERE id IN (SELECT id FROM "원본_가입" WHERE day = '2025-04-22' AND game_id = 'A' ORDER BY id LIMIT 41)""")
    # 2. 서비스가 읽지 않는 시험용 게임만 원본에 더 있음
    con.execute("""INSERT INTO "원본_설치" SELECT 'T' || range, 'TEST', DATE '2025-04-30' FROM range(12)""")
    # 3. 줄 수는 같은데 같은 계정이 두 번 들어옴
    con.execute("""UPDATE "사본_가입" SET id = (SELECT MIN(id) FROM "원본_가입" WHERE day = '2025-05-08' AND game_id = 'B')
                   WHERE id = (SELECT MAX(id) FROM "원본_가입" WHERE day = '2025-05-08' AND game_id = 'B')""")
    # 4. 서비스가 받아 간 뒤에 원본이 고쳐짐
    con.execute("""INSERT INTO "원본_설치" SELECT 'L' || range, 'C', DATE '2025-05-11' FROM range(9)""")
    return {("설치", date(2025, 5, 11)): datetime(2025, 5, 12, 9, 20)}      # 날짜별로 원본이 고쳐진 시각
