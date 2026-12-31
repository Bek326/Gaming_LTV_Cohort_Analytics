SET client_encoding = 'UTF8';
-- =====================================================================
-- Gaming_LTV_Cohort_Analytics: schema (PostgreSQL 12+)
-- Run order: 01_create_tables -> 02_load_data -> 03_analysis_queries
-- Note: the "gaming" schema is dropped and created again.
-- =====================================================================
DROP SCHEMA IF EXISTS gaming CASCADE;
CREATE SCHEMA gaming;

CREATE TABLE gaming.users (
    user_id       INTEGER PRIMARY KEY,
    install_date  DATE NOT NULL,
    install_month CHAR(7) NOT NULL,
    channel       TEXT NOT NULL,
    country       TEXT NOT NULL,
    os            TEXT NOT NULL,
    device_tier   TEXT NOT NULL CHECK (device_tier IN ('low', 'mid', 'high'))
);

-- One row per user per active day. Tracked only for user_id <= 18000.
CREATE TABLE gaming.sessions (
    user_id      INTEGER NOT NULL REFERENCES gaming.users,
    date         DATE NOT NULL,
    session_min  NUMERIC(8,2) NOT NULL,
    is_first_day SMALLINT NOT NULL,
    PRIMARY KEY (user_id, date)
);

CREATE TABLE gaming.iap_purchases (
    user_id    INTEGER NOT NULL REFERENCES gaming.users,
    ts         TIMESTAMP NOT NULL,
    amount_usd NUMERIC(10,2) NOT NULL CHECK (amount_usd > 0),
    iap_item   TEXT NOT NULL
);

CREATE TABLE gaming.ads_events (
    user_id         INTEGER NOT NULL REFERENCES gaming.users,
    date            DATE NOT NULL,
    impressions     INTEGER NOT NULL,
    rewarded_videos INTEGER NOT NULL
);

CREATE TABLE gaming.cac (
    channel TEXT PRIMARY KEY,
    cac     NUMERIC(8,2) NOT NULL
);

CREATE INDEX ON gaming.iap_purchases (user_id);
CREATE INDEX ON gaming.ads_events (user_id);

-- One row per user. is_tracked matters: sessions and ads exist only for tracked users.
CREATE VIEW gaming.view_users AS
SELECT u.*,
       u.user_id <= 18000                     AS is_tracked,
       DATE '2025-12-31' - u.install_date     AS days_observed,
       COALESCE(i.iap, 0)                     AS iap_revenue,
       COALESCE(a.ad, 0)                      AS ad_revenue
FROM gaming.users u
LEFT JOIN (SELECT user_id, SUM(amount_usd) AS iap FROM gaming.iap_purchases GROUP BY user_id) i USING (user_id)
LEFT JOIN (SELECT user_id, SUM(impressions * 0.002 + rewarded_videos * 0.005) AS ad FROM gaming.ads_events GROUP BY user_id) a USING (user_id);
