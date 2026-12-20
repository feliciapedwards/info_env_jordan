# Weekly export validation

`validate_data.py` uses Python standard libraries in the existing extraction
environment. It does not load `.env`, connect to Databricks, repair data, or run
training. No dependency changes are required. The default input path is relative
to the script, so validation can run from any working directory.

From the repository root:

```bash
.venv/bin/python -B -m unittest discover -s ml/tests -v
.venv/bin/python -B ml/validate_data.py --as-of 2026-12-13 \
  --report ml/data/validation_report.md \
  --json-report ml/data/validation_report.json
```

Omit `--as-of` to use the local execution date. Reports are always printed to
stdout; file output is optional. Generated reports in `ml/data/` are ignored by
Git alongside the dataset. Input and report paths must differ. Exit status is
**1 for critical failures**, **0 for passes with or without warnings**, and **2
for invalid CLI arguments**. Report write failures also return 1.

## Contract and severity

Required fields match `export_gold_data.py`:

| Field | Type / domain |
|---|---|
| week_start_date | ISO date or naive midnight timestamp; Sunday |
| total_events | Nonnegative integer-valued number |
| protests_count | Nonnegative integer-valued number |
| demonstrations_count | Nonnegative integer-valued number |
| total_articles | Nonnegative integer-valued number |
| avg_media_tone | Finite number in −100–100 |
| avg_trend_score | Finite number in 0–100 |
| economic_search_intensity | Finite number in 0–100 |

Integer counts must fit signed 64-bit integers, matching Gold's BIGINT counts.

Critical checks cover missing/duplicate headers, malformed records, too few rows,
invalid types or non-finite numbers, missing dates/counts, repeated observations
or dates, non-Sunday/future dates, descending date order, missing interior calendar
weeks, negative counts, domain violations, and inconsistent event subsets.
Protests are a subset of demonstrations, which are a subset of total events:
`0 <= protests_count <= demonstrations_count <= total_events`. These overlapping
counts must not be added together.

Missing media tone or search values warn rather than fail: incomplete source
coverage is worth investigating and is distinct from malformed numeric values.
This validation does **not** certify incomplete features as training-ready.
Empty cells and case-insensitive `null`, `none`, `NA`, `N/A`, `NaN` are missing;
infinity is invalid. Missing percentages use the full input row count.

At least one row is required by default (`--min-rows` changes this critical
threshold). Fewer than 52 distinct valid dates warns (`--warning-min-weeks`).
Neither threshold establishes sufficient training data. Export age greater than
28 days warns (`--max-age-days`); historical research extracts may be intentionally
old. Calendar checks cover only the observed Sunday bounds and cannot detect
missing leading/trailing history without an external coverage contract.

Potential outliers use inclusive linear quartiles and fences at Q1 − 1.5×IQR
and Q3 + 1.5×IQR, with at least four numeric observations. Zero IQR is explicitly
reported; deviations from the quartiles are flagged. Counts, financial shocks,
and protest spikes can legitimately have heavy tails. All parseable records,
including duplicates, enter diagnostics; nothing is deleted or imputed. Repair
the upstream grain before interpreting quartiles. Constant columns warn.
IQR is skipped for a column with critical domain violations until those are repaired.

## Source coverage limitations

The report measures parseable fields for ACLED, GDELT and Google Trends, including
distinct dates and date ranges. It separately reports zero counts and domain
failures. Numeric presence is not evidence of upstream completeness. Zero is
preserved as a value; it is never automatically treated as missing. This export
contains no World Bank variables.

The Gold model coalesces some absent source aggregates to zero and does not export
source observation counts or load timestamps. Actual ingestion completeness,
keyword coverage and partial weeks therefore cannot be established from this CSV.
An explicit warning remains even on otherwise valid data. Add upstream source
counts, coverage flags and timestamps before relying on availability claims.

## Gold SQL inspection (unchanged)

`models/gold/unified_weekly_indicators.sql` has several upstream repair needs:

1. `weekly_spine` selects distinct **week_start_date, YEAR(event_date),
   WEEKOFYEAR(event_date)**. A Sunday-start week can span ISO week numbers or
   calendar years, so multiple spine rows can share a start date. Joins then
   repeat weekly aggregates. Build a continuous date spine with one row per
   Sunday; derive all calendar labels from that spine key.
2. The spine comes only from ACLED event dates. Weeks with no recorded events
   disappear even if media/search data exists. Generate the calendar from explicit
   coverage bounds, and distinguish confirmed zero events from unavailable data.
3. `COUNT(DISTINCT admin1)` references a field renamed to `governorate_name` in
   silver. Reconcile the schema before rebuilding.
4. `AVG(CASE ... THEN trend_score ELSE 0 END)` dilutes economic keyword interest
   with unrelated terms and returns zero when no selected terms match. Inspect
   actual keyword labels and ingestion coverage; use a filtered average plus a
   contributing-observation count. An all-zero exported signal is a warning,
   not proof of the root cause.
5. `COALESCE(total_articles, 0)` conceals absent media coverage. Preserve source
   availability separately. `AVG(avg_tone)` is unweighted across topic aggregates;
   review weighting and article overlap before interpreting total coverage.
6. The export's seven-day cutoff avoids recent partial calendar weeks, but cannot
   certify completed source loads or historical point-in-time availability.

The current export may have been built with different deployed SQL. These are
static findings; verify them against the deployed model and source data before
repair. Do not merely drop duplicated CSV rows or fill absent weeks with zeros.

Recommended sequence: repair source/calendar contracts and schema references,
rebuild Gold, regenerate the export, rerun this validator, review source gaps and
outliers, then begin exploratory analysis and leakage-safe forecasting work.
No model training, commits, or pushes are part of this stage.
