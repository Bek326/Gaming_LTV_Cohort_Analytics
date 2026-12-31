SET client_encoding = 'UTF8';
-- =====================================================================
-- Gaming_LTV_Cohort_Analytics: analytical queries (PostgreSQL 12+)
-- Executed on PostgreSQL 17; results match the notebooks in Python/.
-- Retention and ad revenue use tracked users only (see gaming.view_users).
-- =====================================================================

-- 1. Retention by channel: active exactly on day N, users observed for at least N days
WITH days AS (
    SELECT unnest(ARRAY[1, 7, 30, 90]) AS n
), base AS (
    SELECT u.channel, d.n, s.user_id IS NOT NULL AS active
    FROM gaming.view_users u
    CROSS JOIN days d
    LEFT JOIN gaming.sessions s ON s.user_id = u.user_id AND s.date = u.install_date + d.n
    WHERE u.is_tracked AND u.days_observed >= d.n
)
SELECT COALESCE(channel, 'All channels')                           AS channel,
       ROUND(100 * AVG(active::int) FILTER (WHERE n = 1), 2)       AS d1_pct,
       ROUND(100 * AVG(active::int) FILTER (WHERE n = 7), 2)       AS d7_pct,
       ROUND(100 * AVG(active::int) FILTER (WHERE n = 30), 2)      AS d30_pct,
       ROUND(100 * AVG(active::int) FILTER (WHERE n = 90), 2)      AS d90_pct
FROM base
GROUP BY ROLLUP (channel)
ORDER BY d1_pct DESC;

-- 2. LTV against CAC. Purchases: all installs. Ads: tracked users only.
SELECT u.channel,
       COUNT(*)                                                                    AS installs,
       ROUND(AVG(iap_revenue) + AVG(ad_revenue) FILTER (WHERE is_tracked), 2)      AS ltv_usd,
       c.cac                                                                       AS cac_usd,
       ROUND((AVG(iap_revenue) + AVG(ad_revenue) FILTER (WHERE is_tracked)) / NULLIF(c.cac, 0), 2) AS ltv_to_cac
FROM gaming.view_users u
JOIN gaming.cac c USING (channel)
GROUP BY u.channel, c.cac
ORDER BY ltv_to_cac DESC NULLS LAST;

-- 3. Payback: first day when cumulative purchases per install reach the CAC (users observed 90+ days)
WITH mature AS (
    SELECT channel, COUNT(*) AS installs FROM gaming.view_users WHERE days_observed >= 90 GROUP BY channel
), daily AS (
    SELECT u.channel, p.ts::date - u.install_date AS day, SUM(p.amount_usd) AS revenue
    FROM gaming.iap_purchases p
    JOIN gaming.view_users u USING (user_id)
    WHERE u.days_observed >= 90
    GROUP BY 1, 2
), cumulative AS (
    SELECT d.channel, d.day, SUM(d.revenue) OVER (PARTITION BY d.channel ORDER BY d.day) / m.installs AS ltv
    FROM daily d JOIN mature m USING (channel)
)
SELECT c.channel, c.cac AS cac_usd, MIN(x.day) FILTER (WHERE x.ltv >= c.cac AND x.day <= 90) AS payback_day
FROM gaming.cac c
JOIN cumulative x USING (channel)
WHERE c.cac > 0
GROUP BY c.channel, c.cac
ORDER BY payback_day;

-- 4. Concentration of purchases among payers
WITH payers AS (
    SELECT iap_revenue,
           ROW_NUMBER() OVER (ORDER BY iap_revenue DESC) AS rn,
           COUNT(*) OVER ()                              AS n
    FROM gaming.view_users WHERE iap_revenue > 0
)
SELECT MAX(n)                                                                                   AS payers,
       ROUND(100 * SUM(iap_revenue) FILTER (WHERE rn <= ROUND(n * 0.01)) / SUM(iap_revenue), 1) AS top_1pct_of_payers,
       ROUND(100 * SUM(iap_revenue) FILTER (WHERE rn <= ROUND(n * 0.10)) / SUM(iap_revenue), 1) AS top_10pct_of_payers,
       ROUND(100 * SUM(iap_revenue) FILTER (WHERE rn <= 600) / SUM(iap_revenue), 1)             AS top_1pct_of_installs
FROM payers;

-- 5. Monthly cohorts: installs, payers, revenue per install, D1 retention
SELECT u.install_month,
       COUNT(*)                                                          AS installs,
       ROUND(100 * AVG((u.iap_revenue > 0)::int), 2)                     AS payer_pct,
       ROUND(AVG(u.iap_revenue), 2)                                      AS iap_per_install_usd,
       ROUND(100 * AVG((s.user_id IS NOT NULL)::int) FILTER (WHERE u.is_tracked AND u.days_observed >= 1), 1) AS d1_pct
FROM gaming.view_users u
LEFT JOIN gaming.sessions s ON s.user_id = u.user_id AND s.date = u.install_date + 1
GROUP BY u.install_month
ORDER BY u.install_month;

-- 6. Payer rate and average purchases per payer by channel
SELECT channel,
       COUNT(*) FILTER (WHERE iap_revenue > 0)                       AS payers,
       ROUND(100 * AVG((iap_revenue > 0)::int), 2)                   AS payer_pct,
       ROUND(AVG(iap_revenue) FILTER (WHERE iap_revenue > 0), 2)     AS arppu_usd,
       PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY iap_revenue) FILTER (WHERE iap_revenue > 0) AS median_payer_usd
FROM gaming.view_users
GROUP BY channel
ORDER BY payer_pct DESC;

-- 7. Device tier
SELECT device_tier, COUNT(*) AS users,
       ROUND(100 * AVG((iap_revenue > 0)::int), 2) AS payer_pct,
       ROUND(AVG(iap_revenue), 2)                  AS iap_per_install_usd
FROM gaming.view_users
GROUP BY device_tier
ORDER BY payer_pct DESC;

-- 8. What sells: items by revenue
SELECT iap_item, COUNT(*) AS purchases, SUM(amount_usd) AS revenue_usd,
       ROUND(100 * SUM(amount_usd) / SUM(SUM(amount_usd)) OVER (), 1) AS revenue_share_pct,
       ROUND(AVG(amount_usd), 2) AS avg_purchase_usd
FROM gaming.iap_purchases
GROUP BY iap_item
ORDER BY revenue_usd DESC;
