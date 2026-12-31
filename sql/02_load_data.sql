-- Loads the CSV files. Run with psql from the project root: paths are relative.
\set ON_ERROR_STOP on
\copy gaming.users         FROM 'data/users.csv'         WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy gaming.sessions      FROM 'data/sessions.csv'      WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy gaming.iap_purchases FROM 'data/iap_purchases.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy gaming.ads_events    FROM 'data/ads_events.csv'    WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy gaming.cac           FROM 'data/cac.csv'           WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
ANALYZE;
SELECT 'users' AS table_name, COUNT(*) AS rows FROM gaming.users
UNION ALL SELECT 'sessions',      COUNT(*) FROM gaming.sessions
UNION ALL SELECT 'iap_purchases', COUNT(*) FROM gaming.iap_purchases
UNION ALL SELECT 'ads_events',    COUNT(*) FROM gaming.ads_events
UNION ALL SELECT 'cac',           COUNT(*) FROM gaming.cac;
