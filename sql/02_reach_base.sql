-- 단계 도달률의 분모. 단계를 셀 수 있는 설치만 1건 = 1줄로 남긴다
-- 단계 로그를 모으기 전의 설치를 분모에 넣으면, 아무도 앱을 켜지 않은 것처럼 나온다
CREATE OR REPLACE TABLE reach_base AS
SELECT
    i.install_id,
    i.game_id,
    g.step_log_from
FROM raw_installs AS i
JOIN games AS g ON g.game_id = i.game_id
WHERE i.installed_at + INTERVAL '9 hours' >= g.step_log_from
  -- 24시간이 다 지난 설치만
  AND i.installed_at + INTERVAL '33 hours' <= g.collected_until;
