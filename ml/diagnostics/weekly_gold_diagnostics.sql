-- READ-ONLY INVESTIGATION: run individual statements in Databricks SQL.
-- No statement creates, changes, deletes, or refreshes a table or view.
-- Queries have NOT been executed against the warehouse in this investigation:
-- the existing connection could not be established. Inspect Q00 first for drift.
-- Fixed as-of date: 2026-12-13. Historical coverage is not ingestion freshness.

-- Q00. Inspect available columns before using source-specific metadata.
SELECT table_schema, table_name, column_name, data_type
FROM info_env_jordan.information_schema.columns
WHERE table_schema IN ('bronze', 'silver', 'gold')
  AND table_name IN ('acled_jordan_events', 'gdelt_jordan_topics',
                     'google_trends', 'unified_weekly_indicators')
ORDER BY table_schema, table_name, ordinal_position;

-- Q01. Minimal counterexample: the first two dates share a Sunday but not an ISO week.
WITH examples AS (
  SELECT * FROM VALUES
    (DATE '2022-01-09'), (DATE '2022-01-10'),
    (DATE '2023-12-31'), (DATE '2024-01-01') AS t(event_date)
)
SELECT event_date,
  CAST(DATE_TRUNC('WEEK', event_date + INTERVAL 1 DAY) - INTERVAL 1 DAY AS DATE) AS sunday_start,
  YEAR(event_date) AS event_year, WEEKOFYEAR(event_date) AS iso_week
FROM examples ORDER BY event_date;

-- Q02. Reconstruct the checked-in faulty spine and compare its multiplicities to live Gold.
-- Matching dates/multiplicities support this root cause; mismatch indicates deployment/data drift.
WITH projected_spine AS (
  SELECT DISTINCT
    CAST(DATE_TRUNC('WEEK', event_date + INTERVAL 1 DAY) - INTERVAL 1 DAY AS DATE) AS week_start_date,
    YEAR(event_date) AS event_year, WEEKOFYEAR(event_date) AS iso_week
  FROM info_env_jordan.silver.acled_jordan_events
  WHERE event_date >= DATE '2020-01-01'
), projected AS (
  SELECT week_start_date, COUNT(*) AS projected_rows,
    COLLECT_SET(NAMED_STRUCT('year', event_year, 'iso_week', iso_week)) AS calendar_labels
  FROM projected_spine GROUP BY week_start_date
), actual AS (
  SELECT CAST(week_start_date AS DATE) AS week_start_date, COUNT(*) AS actual_rows
  FROM info_env_jordan.gold.unified_weekly_indicators GROUP BY 1
)
SELECT COALESCE(p.week_start_date, a.week_start_date) AS week_start_date,
       p.projected_rows, a.actual_rows, p.calendar_labels
FROM projected p FULL OUTER JOIN actual a USING (week_start_date)
WHERE p.projected_rows > 1 OR a.actual_rows > 1
   OR NOT (p.projected_rows <=> a.actual_rows)
ORDER BY week_start_date;

-- Q03. Observation coverage independently for ALL THREE SOURCES, BOTH LAYERS.
-- No observed maximum here certifies a successful/recent API load.
WITH observations AS (
  SELECT 'bronze' AS layer, 'ACLED' AS source, CAST(event_date AS STRING) AS raw_date
  FROM info_env_jordan.bronze.acled_jordan_events
  UNION ALL SELECT 'silver', 'ACLED', CAST(event_date AS STRING)
  FROM info_env_jordan.silver.acled_jordan_events
  UNION ALL SELECT 'bronze', 'GDELT', CAST(article_date AS STRING)
  FROM info_env_jordan.bronze.gdelt_jordan_topics
  UNION ALL SELECT 'silver', 'GDELT', CAST(article_date AS STRING)
  FROM info_env_jordan.silver.gdelt_jordan_topics
  UNION ALL SELECT 'bronze', 'Google Trends', CAST(event_date AS STRING)
  FROM info_env_jordan.bronze.google_trends
  UNION ALL SELECT 'silver', 'Google Trends', CAST(event_date AS STRING)
  FROM info_env_jordan.silver.google_trends
), typed AS (
  SELECT *, TRY_CAST(raw_date AS DATE) AS observation_date FROM observations
)
SELECT layer, source, COUNT(*) AS rows,
  COUNT_IF(raw_date IS NULL OR observation_date IS NULL) AS null_or_invalid_dates,
  MIN(observation_date) AS first_observation, MAX(observation_date) AS latest_observation,
  COUNT(DISTINCT CAST(DATE_TRUNC('WEEK', observation_date + INTERVAL 1 DAY)
    - INTERVAL 1 DAY AS DATE)) AS observed_weeks,
  DATEDIFF(DATE '2026-12-13', MAX(observation_date)) AS observation_age_days
FROM typed GROUP BY layer, source ORDER BY source, layer;

-- Q04. Source rows in the six missing weeks AND the post-export tail.
-- Upper bound is the last completed Sunday-start week as of 2026-12-13.
-- Null joined counts mean no rows observed: they are deliberately NOT zero-filled.
WITH calendar AS (
  SELECT EXPLODE(SEQUENCE(DATE '2022-01-02', DATE '2026-12-06', INTERVAL 7 DAYS)) AS week_start_date
), observations AS (
  SELECT 'bronze_acled' AS relation, TRY_CAST(event_date AS DATE) AS observation_date
  FROM info_env_jordan.bronze.acled_jordan_events
  UNION ALL SELECT 'silver_acled', TRY_CAST(event_date AS DATE)
  FROM info_env_jordan.silver.acled_jordan_events
  UNION ALL SELECT 'bronze_gdelt', TRY_CAST(article_date AS DATE)
  FROM info_env_jordan.bronze.gdelt_jordan_topics
  UNION ALL SELECT 'silver_gdelt', TRY_CAST(article_date AS DATE)
  FROM info_env_jordan.silver.gdelt_jordan_topics
  UNION ALL SELECT 'bronze_trends', TRY_CAST(event_date AS DATE)
  FROM info_env_jordan.bronze.google_trends
  UNION ALL SELECT 'silver_trends', TRY_CAST(event_date AS DATE)
  FROM info_env_jordan.silver.google_trends
  UNION ALL SELECT 'gold', CAST(week_start_date AS DATE)
  FROM info_env_jordan.gold.unified_weekly_indicators
), weekly AS (
  SELECT relation, CAST(DATE_TRUNC('WEEK', observation_date + INTERVAL 1 DAY)
    - INTERVAL 1 DAY AS DATE) AS week_start_date, COUNT(*) AS source_rows
  FROM observations WHERE observation_date IS NOT NULL GROUP BY 1, 2
)
SELECT c.week_start_date,
  MAX(CASE WHEN w.relation = 'bronze_acled' THEN w.source_rows END) AS bronze_acled_rows,
  MAX(CASE WHEN w.relation = 'silver_acled' THEN w.source_rows END) AS silver_acled_rows,
  MAX(CASE WHEN w.relation = 'bronze_gdelt' THEN w.source_rows END) AS bronze_gdelt_rows,
  MAX(CASE WHEN w.relation = 'silver_gdelt' THEN w.source_rows END) AS silver_gdelt_rows,
  MAX(CASE WHEN w.relation = 'bronze_trends' THEN w.source_rows END) AS bronze_trends_rows,
  MAX(CASE WHEN w.relation = 'silver_trends' THEN w.source_rows END) AS silver_trends_rows,
  MAX(CASE WHEN w.relation = 'gold' THEN w.source_rows END) AS gold_rows
FROM calendar c LEFT JOIN weekly w USING (week_start_date)
WHERE c.week_start_date IN (
  DATE '2023-05-28', DATE '2024-12-01', DATE '2025-01-19',
  DATE '2025-01-26', DATE '2025-03-02', DATE '2025-06-01'
) OR c.week_start_date > DATE '2025-06-08'
GROUP BY c.week_start_date ORDER BY c.week_start_date;

-- Q05. Actual English/Arabic keyword inventory and per-keyword date coverage.
-- Normalized form is diagnostic: do not silently conflate language/aliases.
WITH trends AS (
  SELECT 'bronze' AS layer, search_term, TRY_CAST(event_date AS DATE) AS event_date,
    TRY_CAST(trend_score AS DOUBLE) AS trend_score
  FROM info_env_jordan.bronze.google_trends
  UNION ALL
  SELECT 'silver', search_term, TRY_CAST(event_date AS DATE), TRY_CAST(trend_score AS DOUBLE)
  FROM info_env_jordan.silver.google_trends
)
SELECT layer, search_term, LOWER(TRIM(search_term)) AS normalized_term,
  COUNT(*) AS rows, MIN(event_date) AS first_date, MAX(event_date) AS last_date,
  COUNT(DISTINCT event_date) AS dates,
  COUNT_IF(trend_score IS NULL) AS null_scores,
  COUNT_IF(trend_score > 0) AS positive_scores,
  COUNT_IF(trend_score < 0 OR trend_score > 100 OR ISNAN(trend_score)) AS invalid_scores,
  AVG(trend_score) AS mean_score
FROM trends GROUP BY layer, search_term ORDER BY search_term, layer;

-- Q06. Explain zero legacy economic interest and distinguish mapping failure from true zeros.
-- Candidate economic mapping exactly mirrors ingestion's 14 economic_terms (not a deployed seed).
-- The normalized legacy comparator isolates normalization effects from expanded mapping effects.
WITH economic_terms AS (
  SELECT * FROM VALUES
    ('inflation', 'English'), ('التضخم', 'Arabic'),
    ('fuel prices', 'English'), ('أسعار الوقود', 'Arabic'),
    ('unemployment', 'English'), ('البطالة', 'Arabic'),
    ('jobs', 'English'), ('وظائف', 'Arabic'),
    ('cost of living', 'English'), ('تكلفة المعيشة', 'Arabic'),
    ('electricity prices', 'English'), ('أسعار الكهرباء', 'Arabic'),
    ('food prices', 'English'), ('أسعار المواد الغذائية', 'Arabic') AS t(term, language)
), scored AS (
  SELECT CAST(DATE_TRUNC('WEEK', s.event_date + INTERVAL 1 DAY)
      - INTERVAL 1 DAY AS DATE) AS week_start_date,
    s.search_term, s.trend_score, e.term AS mapped_term, e.language
  FROM info_env_jordan.silver.google_trends s
  LEFT JOIN economic_terms e ON LOWER(TRIM(s.search_term)) = e.term
), weekly AS (
  SELECT week_start_date, COUNT(*) AS all_term_rows,
    COUNT_IF(search_term IN ('unemployment', 'inflation', 'economy', 'prices')) AS legacy_rows,
    COUNT_IF(search_term IN ('unemployment', 'inflation', 'economy', 'prices')
      AND trend_score > 0) AS legacy_positive_rows,
    COUNT_IF(mapped_term IS NOT NULL) AS mapped_economic_rows,
    COUNT(DISTINCT mapped_term) AS mapped_economic_terms,
    COUNT_IF(mapped_term IS NOT NULL AND trend_score > 0) AS mapped_positive_rows,
    COUNT_IF(mapped_term IS NOT NULL AND language = 'Arabic') AS mapped_arabic_rows,
    AVG(CASE WHEN search_term IN ('unemployment', 'inflation', 'economy', 'prices')
      THEN trend_score ELSE 0 END) AS legacy_else_zero_avg,
    AVG(CASE WHEN search_term IN ('unemployment', 'inflation', 'economy', 'prices')
      THEN trend_score END) AS legacy_filtered_avg,
    AVG(CASE WHEN LOWER(TRIM(search_term)) IN ('unemployment', 'inflation', 'economy', 'prices')
      THEN trend_score END) AS normalized_legacy_filtered_avg,
    AVG(CASE WHEN mapped_term IS NOT NULL THEN trend_score END) AS candidate_mapped_avg
  FROM scored GROUP BY week_start_date
)
SELECT w.*, g.economic_search_intensity AS deployed_gold_value
FROM weekly w LEFT JOIN info_env_jordan.gold.unified_weekly_indicators g
  ON CAST(g.week_start_date AS DATE) = w.week_start_date
ORDER BY w.week_start_date;

-- Q07. GDELT duplicate date/topic grain (existing silver SQL does not deduplicate).
WITH topics AS (
  SELECT 'bronze' AS layer, TRY_CAST(article_date AS DATE) AS article_date, topic
  FROM info_env_jordan.bronze.gdelt_jordan_topics
  UNION ALL SELECT 'silver', TRY_CAST(article_date AS DATE), topic
  FROM info_env_jordan.silver.gdelt_jordan_topics
)
SELECT layer, article_date, topic, COUNT(*) AS rows
FROM topics GROUP BY layer, article_date, topic HAVING COUNT(*) > 1
ORDER BY layer, article_date, topic;

-- Q08. Verify aggregate reconciliation and trace high event-count weeks to silver.
-- Includes all weeks, not just outliers; no event records are removed.
WITH events AS (
  SELECT CAST(DATE_TRUNC('WEEK', event_date + INTERVAL 1 DAY)
    - INTERVAL 1 DAY AS DATE) AS week_start_date,
    COUNT(*) AS silver_events, COUNT_IF(event_type = 'Protests') AS silver_protests,
    COUNT_IF(disorder_type = 'Demonstrations') AS silver_demonstrations
  FROM info_env_jordan.silver.acled_jordan_events
  WHERE event_date >= DATE '2020-01-01' GROUP BY 1
), gold AS (
  SELECT CAST(week_start_date AS DATE) AS week_start_date, COUNT(*) AS gold_rows,
    MIN(total_events) AS min_gold_events, MAX(total_events) AS max_gold_events,
    SUM(total_events) AS sum_gold_events,
    MIN(protests_count) AS min_gold_protests, MAX(protests_count) AS max_gold_protests,
    MIN(demonstrations_count) AS min_gold_demonstrations,
    MAX(demonstrations_count) AS max_gold_demonstrations
  FROM info_env_jordan.gold.unified_weekly_indicators GROUP BY 1
)
SELECT COALESCE(e.week_start_date, g.week_start_date) AS week_start_date, e.* EXCEPT(week_start_date),
       g.* EXCEPT(week_start_date)
FROM events e FULL OUTER JOIN gold g USING (week_start_date)
ORDER BY silver_events DESC NULLS LAST, week_start_date;

-- Q09. Incremental/source-update time is NOT ingestion time; processed_at is transformation time.
-- Verify timestamp types in Q00. ACLED source timestamp is expected to be Unix seconds.
SELECT 'ACLED bronze source record update' AS clock,
       MAX(TO_TIMESTAMP(FROM_UNIXTIME(TRY_CAST(timestamp AS BIGINT)))) AS latest_timestamp
FROM info_env_jordan.bronze.acled_jordan_events
UNION ALL SELECT 'ACLED silver transformation', MAX(processed_at)
FROM info_env_jordan.silver.acled_jordan_events
UNION ALL SELECT 'GDELT silver transformation', MAX(processed_at)
FROM info_env_jordan.silver.gdelt_jordan_topics
UNION ALL SELECT 'Google Trends silver transformation', MAX(processed_at)
FROM info_env_jordan.silver.google_trends
UNION ALL SELECT 'Gold transformation', MAX(processed_at)
FROM info_env_jordan.gold.unified_weekly_indicators;

-- Q10. Delta write history: run separately for relation versions/last writes.
-- Check operation, timestamp and metrics. A recent write is not proof of full source coverage.
DESCRIBE HISTORY info_env_jordan.bronze.acled_jordan_events LIMIT 5;
DESCRIBE HISTORY info_env_jordan.bronze.gdelt_jordan_topics LIMIT 5;
DESCRIBE HISTORY info_env_jordan.bronze.google_trends LIMIT 5;
DESCRIBE HISTORY info_env_jordan.silver.acled_jordan_events LIMIT 5;
DESCRIBE HISTORY info_env_jordan.silver.gdelt_jordan_topics LIMIT 5;
DESCRIBE HISTORY info_env_jordan.silver.google_trends LIMIT 5;
DESCRIBE HISTORY info_env_jordan.gold.unified_weekly_indicators LIMIT 5;

-- Q11. PROPOSED CALENDAR ONLY, not a transformation change.
-- 2022-01-02..2025-06-08 illustrates the observed research window: exactly 180 Sundays.
-- Future dbt vars must come from an explicit approved research/source-coverage contract.
-- Do not set the end from the maximum ACLED event date or silently extend with zeros.
WITH bounds AS (
  SELECT DATE '2022-01-02' AS start_week, DATE '2025-06-08' AS end_week
), calendar AS (
  SELECT EXPLODE(SEQUENCE(start_week, end_week, INTERVAL 7 DAYS)) AS week_start_date
  FROM bounds WHERE start_week <= end_week
)
SELECT week_start_date, YEAR(week_start_date) AS calendar_year_of_week_start,
       ROW_NUMBER() OVER (ORDER BY week_start_date) AS week_index
FROM calendar ORDER BY week_start_date;
