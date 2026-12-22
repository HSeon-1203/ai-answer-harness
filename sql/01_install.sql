-- 설치 1건 = 1줄. 누가 어디서 들어왔고, 이 설치에서 언제 가입했는지를 붙인다
CREATE OR REPLACE TABLE install AS

-- 원천 시각은 UTC라서 먼저 한국 시간으로 바꾼다. 날짜별로 셀 때 하루가 밀리지 않게
WITH installs AS (
    SELECT
        i.install_id,
        i.game_id,
        g.game_name,
        g.genre,
        i.os,
        i.country,
        i.campaign_id,
        i.installed_at + INTERVAL '9 hours' AS installed_at,
        -- 설치한 뒤 로그를 몇 시간이나 지켜봤나. 72시간이 안 지난 설치는 72시간 가입률에서 뺀다
        DATEDIFF('second', i.installed_at + INTERVAL '9 hours', g.collected_until) / 3600.0 AS observed_hours
    FROM raw_installs AS i
    JOIN games AS g ON g.game_id = i.game_id
),

-- 이 설치에서 만든 계정. 7일까지만 세어 먼저 설치한 쪽이 유리하지 않게 한다
signups AS (
    SELECT
        i.install_id,
        MIN(s.signed_up_at + INTERVAL '9 hours') AS first_signup_at,
        COUNT(DISTINCT s.account_id) AS account_count
    FROM installs AS i
    JOIN raw_signups AS s
        ON s.install_id = i.install_id
        AND s.signed_up_at + INTERVAL '9 hours' <= i.installed_at + INTERVAL '7 days'
    GROUP BY i.install_id
),

-- 예전 유저: 설치 뒤 24시간 안에 로그인한 계정이, 이 설치보다 먼저 만들어져 있었다
returning_installs AS (
    SELECT DISTINCT i.install_id
    FROM installs AS i
    JOIN raw_logins AS l
        ON l.install_id = i.install_id
        AND l.logged_in_at + INTERVAL '9 hours' <= i.installed_at + INTERVAL '24 hours'
    JOIN raw_signups AS s
        ON s.account_id = l.account_id
        AND s.signed_up_at + INTERVAL '9 hours' < i.installed_at
)

SELECT
    i.install_id,
    i.game_id,
    i.game_name,
    i.genre,
    i.installed_at,
    CAST(i.installed_at AS DATE) AS install_date,
    i.os,
    i.country,
    CASE WHEN i.campaign_id IS NULL THEN 'organic' ELSE 'ad' END AS channel,
    COALESCE(c.media, CASE WHEN i.campaign_id IS NULL THEN '오가닉' ELSE '이름 미등록' END) AS media,
    -- 캠페인 사전에 이름이 없는 광고도 버리지 않는다. 버리면 설치 수가 줄어든다
    COALESCE(c.campaign_name, CASE WHEN i.campaign_id IS NULL THEN '오가닉' ELSE '이름 미등록' END) AS campaign_name,
    s.first_signup_at,
    DATEDIFF('second', i.installed_at, s.first_signup_at) / 3600.0 AS hours_to_signup,
    COALESCE(CAST(s.first_signup_at AS DATE) = CAST(i.installed_at AS DATE), FALSE) AS signed_up_same_day,
    COALESCE(s.account_count, 0) AS account_count,
    r.install_id IS NOT NULL AS is_returning_user,
    i.observed_hours
FROM installs AS i
LEFT JOIN campaigns AS c ON c.campaign_id = i.campaign_id
LEFT JOIN signups AS s ON s.install_id = i.install_id
LEFT JOIN returning_installs AS r ON r.install_id = i.install_id;
