-- 설치 1건 × 도달한 단계 1개 = 1줄. 설치 뒤 24시간 안에 도달한 것만 남긴다
-- 도달하지 못한 단계까지 줄을 만들면 테이블이 단계 수만큼 커져서, 분모는 reach_base로 따로 둔다
CREATE OR REPLACE TABLE step_reach AS

-- 같은 로그가 두 번 남기도 해서 처음 도달한 시각만 쓴다
WITH first_log AS (
    SELECT install_id, step_code, MIN(logged_at) AS logged_at
    FROM raw_step_logs
    GROUP BY install_id, step_code
),

reached AS (
    SELECT
        i.install_id,
        i.game_id,
        m.line,
        m.step_order,
        m.step_name,
        m.os_scope,
        f.logged_at,
        -- 설치보다 앞선 로그도 도달로 본다. 설치 기록이 몇 초 늦게 찍히는 일이 있다
        DATEDIFF('second', i.installed_at, f.logged_at) AS seconds_from_install
    FROM raw_installs AS i
    JOIN games AS g
        ON g.game_id = i.game_id
        AND i.installed_at + INTERVAL '9 hours' >= g.step_log_from
        AND i.installed_at + INTERVAL '33 hours' <= g.collected_until
    JOIN first_log AS f
        ON f.install_id = i.install_id
        AND f.logged_at <= i.installed_at + INTERVAL '24 hours'
    -- 단계 순서는 게임마다 다르다. 그 게임의 순서를 붙인다
    JOIN step_master AS m
        ON m.game_id = i.game_id
        AND m.step_code = f.step_code
)

SELECT
    a.install_id,
    a.game_id,
    a.line,
    a.step_order,
    a.step_name,
    n.step_name AS next_step_name,
    a.os_scope,
    a.seconds_from_install,
    b.install_id IS NOT NULL AS reached_next,
    DATEDIFF('second', a.logged_at, b.logged_at) AS seconds_to_next
FROM reached AS a
-- 같은 묶음(line)의 바로 다음 단계
LEFT JOIN step_master AS n
    ON n.game_id = a.game_id
    AND n.line = a.line
    AND n.step_order = a.step_order + 1
LEFT JOIN reached AS b
    ON b.install_id = a.install_id
    AND b.line = a.line
    AND b.step_order = a.step_order + 1;
