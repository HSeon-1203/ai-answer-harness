-- 계정 1개 = 1줄. 가입한 날 기준으로 세는 숫자는 여기서 나온다
CREATE OR REPLACE TABLE signup AS
SELECT
    s.account_id,
    s.game_id,
    s.install_id,
    s.signed_up_at + INTERVAL '9 hours' AS signed_up_at,
    CAST(s.signed_up_at + INTERVAL '9 hours' AS DATE) AS signup_date,
    -- 같은 설치에서 몇 번째로 만든 계정인가
    ROW_NUMBER() OVER (PARTITION BY s.install_id ORDER BY s.signed_up_at, s.account_id) AS account_order,
    -- 설치한 날부터 며칠 뒤에 가입했나. 예전 설치에서 만든 계정은 설치 기록이 없어 빈칸이다
    DATEDIFF('day',
        CAST(i.installed_at + INTERVAL '9 hours' AS DATE),
        CAST(s.signed_up_at + INTERVAL '9 hours' AS DATE)
    ) AS days_after_install
FROM raw_signups AS s
LEFT JOIN raw_installs AS i ON i.install_id = s.install_id;
