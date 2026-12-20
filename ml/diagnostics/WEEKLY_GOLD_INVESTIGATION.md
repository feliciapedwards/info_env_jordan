# Weekly Gold investigation — approval required before transformation changes

Date: December 13, 2026. Branch: `experiment/harness-ml`.
Instructions reviewed: `ml/AGENTS.md`. This investigation changes only this report
and the accompanying read-only `weekly_gold_diagnostics.sql`. No pipeline logic,
production tables, exported data, outliers, or validator thresholds were changed.

## Evidence and limits

Evidence reviewed: the current CSV; Bronze ingestion notebook source; Silver and
Gold SQL/YAML; `run_dbt.py`; export and validation code; statistical analysis;
local logs/artifact inventory; and relevant Databricks/dbt documentation.

No warehouse query completed. An existing-credential connection attempt failed
with sandbox DNS resolution; the required retry outside the sandbox failed with
a connector `RequestError`. No raw authentication errors or credentials were
printed. Cached CLI OAuth also could not be resolved. This is a connection
limitation, not evidence of a source outage or a particular table's freshness.
Independent live Bronze/Silver coverage and deployed table versions remain
unverified. The SQL pack is ready for an authenticated SQL session; it has not
been warehouse-executed. No new dependencies were installed.

CSV fingerprint: `d837f02879b0a177826897b357e65a41da4713d7a44a08670c80cfc14bc424e3`.
The existing validation found three critical failures and nine warning checks.

## Root-cause analysis

| Issue | Evidence | Conclusion / certainty |
|---|---|---|
| 262 rows, 174 distinct weeks | 88 dates each occur twice; the other 86 occur once. All eight exported fields agree within every repeated date. | Duplication is confirmed in the CSV. |
| Duplicate spine keys | `SELECT DISTINCT` includes Sunday start, `YEAR(event_date)`, and Monday/ISO `WEEKOFYEAR(event_date)`. | Proven SQL design defect and a strong explanation for the CSV; Q02 must reconcile the live source projection to Gold before attributing every duplicate to the deployed SQL. |
| Six missing weeks | Gold's entire spine comes from ACLED events. | Proven design exclusion of event-free weeks. Whether these six are genuinely event-free, un-ingested, filtered in Silver, or absent in a stale deployed table needs Q03/Q04. |
| Last CSV date June 8, 2025 | The export has only a recent-week exclusion, not a June 2025 upper bound. Gold's spine cannot extend beyond the most recent ACLED event's week when freshly built. | The CSV cutoff is confirmed, but the underlying source cutoffs and Gold refresh date are not. A stale Gold table, stale ACLED, or a stale local export are distinct possibilities. |
| Economic search signal always zero | Gold matches four English labels and uses `ELSE 0`; ingestion defines a larger bilingual registry. | Mapping/denominator defects are proven. Missing matched keywords versus genuine zero matched scores versus differently deployed/stale data is unresolved; Q05/Q06 distinguish them. |
| Potential outliers | Strong spikes occur in the same weeks across events, articles and tone. | Warning-level observations to investigate, not proven bad data. Duplicate weighting also affects IQR fences/counts. |
| Export accepted invalid data | Export checks only that the query returns at least one row, then replaces the CSV. | Proven missing enforcement between dbt results, Python validation and publication. |

### Why the week mismatch occurs throughout the year

| Event date | Sunday start | Event year | ISO week |
|---|---|---:|---:|
| 2022-01-09 (Sunday) | 2022-01-09 | 2022 | 1 |
| 2022-01-10 (Monday) | 2022-01-09 | 2022 | 2 |
| 2023-12-31 (Sunday) | 2023-12-31 | 2023 | 52 |
| 2024-01-01 (Monday) | 2023-12-31 | 2024 | 1 |

When events occur on both Sunday and Monday–Saturday, the same Sunday start
survives `DISTINCT` twice. All three subsequent source CTEs aggregate by start
date only, so joining them to the duplicated spine repeats their entire metrics.
The export omits the incompatible year/week fields, making the resulting eight
columns appear exactly duplicated. This is not merely a New Year boundary bug.
Databricks documents Monday starts for both
[weekofyear](https://docs.databricks.com/aws/en/sql/language-manual/functions/weekofyear)
and [date_trunc WEEK](https://docs.databricks.com/aws/en/sql/language-manual/functions/date_trunc).

### Proposed continuous spine (not implemented)

Q11 demonstrates a date-only `EXPLODE(SEQUENCE(start_week, end_week, INTERVAL 7
DAYS))` calendar. Explicit Sunday-aligned research/coverage bounds produce one
row per week independently of event presence. The observed January 2, 2022–June
8, 2025 window contains exactly **180 Sundays**. Bounds must be validated as
non-null, Sunday-aligned and start <= end; the historical example is not a
proposal to hide post-June-2025 missing history.

Generate calendar metadata only after the unique key exists. Use an explicitly
named calendar-year-of-week-start and a sequential index; if ISO labels are
required, expose a consistent ISO year/week pair separately with clear meaning.
Do not retain mixed event-date labels or use the latest event as the approved
coverage end. Build the full calendar, then apply explicit coverage/eligibility
flags. A missing source aggregate remains NULL/unavailable until independent
load evidence certifies a real zero. The final joined output must also be unique;
a unique spine alone cannot protect against a future many-to-many source join.

### Google Trends mapping and missingness

The first production-style Trends ingestion cell defines these economic pairs:

| English | Arabic |
|---|---|
| inflation | التضخم |
| fuel prices | أسعار الوقود |
| unemployment | البطالة |
| jobs | وظائف |
| cost of living | تكلفة المعيشة |
| electricity prices | أسعار الكهرباء |
| food prices | أسعار المواد الغذائية |

It also defines four civil-unrest terms (English/Arabic protests and public
sector strike). A later cell defines eighteen Palestine/Gaza/boycott terms.
The economic/civil-unrest cell overwrites Bronze; the later political cell
appends. Both reset their in-memory rows, catch individual keyword failures and
continue. A partially successful first cell can therefore overwrite full
economic coverage; running only the append cell cannot establish that economic
terms were ever loaded. Current notebook execution counts/empty outputs do not
prove which cells ran in Databricks.

Gold's literal matches are `unemployment`, `inflation`, `economy`, `prices`.
Only the first two are explicitly requested in the current ingestion list.
It excludes all seven Arabic economic terms and five other English economic
terms, including cost of living and fuel prices. Silver additionally discards
the ingested `search_theme`, `search_language` and `geography`. Its timestamp
used for deduplication describes the search time point, not the load: repeated
requests for the same point can tie, and rolling five-year requests can change
the normalization basis. A load/batch timestamp and stable query scope are needed.

For nonnegative scores:

`legacy average = sum(scores for matched terms) / count(all available term rows)`.

Thus unrelated political terms dilute the score, and zero matched terms yield
**zero**, disguising no economic coverage as observed zero interest. Dropping
`ELSE 0` alone fixes that denominator, but does not fix bilingual mapping or
changing keyword composition. An all-zero legacy series does not by itself
prove a term mismatch: matching terms might genuinely all have zero scores.

Proposed mapping: a reviewed explicit seed containing raw term/alias, canonical
concept, language, theme and geography; preserve raw labels; use conservative
trim/case normalization and reviewed Arabic aliases, not automatic stemming.
Define whether the feature means all seven economic concepts or the narrower
legacy group; version that semantic change. Compute only from matched observed
scores, export contributing/expected term counts and language coverage, and
keep absence NULL. Do not interpret separately normalized keywords/languages
as comparable absolute search volumes; consider stable concept/language
components and a fixed, documented weighting policy before combining them.

### Independent source coverage/freshness investigation

| Source | Pipeline finding | Diagnostic needed |
|---|---|---|
| ACLED | Rolling current-year-minus-four ingestion, source update watermark with one-day overlap, merge by event ID. No new records exits the notebook. Quality issues are printed; the critical raise is commented out. Silver filters null identifiers/dates/disorder, casts dates, deduplicates; no explicit June 2025 upper bound. | Q03/Q04 compare Bronze and Silver ranges/gaps. Q09 source update clock and Q10 Delta history distinguish observation time, provider update time and table writes. An empty incremental response is not proof of successful/full coverage. |
| GDELT | `bronze/01_ingest_gdelt.ipynb` collects/displays DOC timeline volume but does not persist the required topic/count/tone table. `analysis/02_ingest_gdelt_eda.py` actually overwrites that table from a Google Sheet. Silver neither deduplicates date/topic nor validates load completeness in SQL. | Q03/Q04 check its own range independently of ACLED; Q07 checks duplicate topic/date grain. Q10 identifies actual writes. Establish the sheet's upstream lineage and refresh process; the API notebook output schema does not match the topic/count/tone schema. |
| Google Trends | Requests `today 5-y`, with per-term failures allowed; overwrite plus append cells; raw time-point timestamp, no durable successful-load ledger. No explicit June 2025 upper bound. | Q03/Q04 stage ranges; Q05 per-term first/last/positive scores; Q06 literal/normalized/bilingual matched counts and feature reconciliation. Inspect which language/theme groups are actually present. |

The six missing weeks are 2023-05-28, 2024-12-01, 2025-01-19, 2025-01-26,
2025-03-02, and 2025-06-01. The 553-day age is the age of the last exported
week as of this review, not the ingestion age of all three sources. Identical
CSV coverage for all sources is imposed by Gold's joins and cannot establish
their independent coverage. `processed_at` records transformation time, not
when the external source was successfully refreshed.

Additional schema mismatch: Gold uses `admin1` while checked-in ACLED Silver
renames it `governorate_name`. A fresh rebuild from these versions should fail
there; an existing exported table is not proof of successful current-source
execution. Q00/Q10 and dbt artifacts are required to identify deployed drift.

## Why existing tests did not prevent export

| Existing control | What it already covers | Gap / action |
|---|---|---|
| Gold `week_start_date` unique + not_null | Duplicate and null weekly keys | Correct test already exists. It would fail on this CSV's equivalent table snapshot. Do not add a second uniqueness test. Require a passing result for the exact exported snapshot. |
| End-to-end weekly count between 50 and 500 | Broad nonempty/plausible size | 262 passes despite only 174 weeks. It does not test calendar equality, reconciliation, keyword coverage, or source load status. |
| Source `freshness` in `models/sources.yml` | GDELT warn/error 2/5 days; Trends 3/7; ACLED 7/14 | Uses observation dates as `loaded_at_field`, not actual load time. `run_dbt.py` never invokes source freshness. Run the existing checks explicitly after reconciling research/live contracts, then add real load timestamps/audit metadata. |
| Source recency data tests | GDELT/Trends 30 days; ACLED 90 | These run only when the corresponding source tests are selected. They don't attest that Gold incorporates the latest Silver data. No passing execution evidence was found. |
| Singular freshness test | Each Bronze maximum is <=365 days old | Would fail if each Bronze table actually ended in June 2025 today, but those ranges are unknown. A recent Bronze maximum also cannot certify all weeks/terms or a current Gold rebuild. Reuse this test rather than duplicate it. |
| Trends accepted_values and score range | Five English labels, scores 0–100; Silver date/term uniqueness | The vocabulary conflicts with current bilingual/political ingestion. Zero passes the valid range. Replace the stale accepted vocabulary with registry integrity; keep range/uniqueness tests. |
| ACLED disorder accepted_values | `Political violence`, `Protests`, `Strategic developments` | Gold counts the `Demonstrations` disorder value, absent from this accepted list. Reconcile actual provider values; don't mask a vocabulary failure. |
| dbt package/model dependencies | Tests reference dbt_utils, dbt_expectations and correlation_causation_summary | No dbt package manifest is checked in; the summary model referenced by a singular test is absent. These are reproducibility blockers, not proven historical execution errors. Resolve ownership/packages; do not exclude failed tests. |
| `run_dbt.py` | Separate dbt run/test subprocesses | Failure is printed without raising. Building a table and later failing tests does not undo its materialization. No fail-closed orchestration ties this notebook to export. |
| `ml/export_gold_data.py` | Query returns rows; atomic temporary-file replacement | Does not invoke dbt tests/freshness or Python validation, and stores no validated table version or invocation lineage. Atomic replacement protects the file write, not data correctness. |

No local `manifest.json`, `run_results.json` or `sources.json` artifacts were
found. The local logs contain no evidence of the weekly uniqueness test running.
This absence does not prove tests never ran remotely. The defensible conclusion
is **missing enforced publication gating**, with remote execution/deployment
history still to retrieve. dbt documents that
[build does not itself run source freshness](https://docs.getdbt.com/docs/deploy/source-freshness).
Use the command appropriate to the installed dbt version (the local 1.x setup
uses `dbt source freshness`), and explicitly fail on errors rather than relying
on a job checkbox or printed warnings.

## Additional tests only where current coverage is insufficient

1. Calendar equality against explicit Sunday bounds, including expected tails;
   Sunday alignment and seven-day continuity. Keep existing unique/not-null.
2. Source-to-Gold aggregate reconciliation on each week, plus availability/NULL
   consistency. A covered source with no events can have zero only with load
   evidence; unavailable sources must not masquerade as zeros. Adapt unconditional
   not-null assertions to explicit coverage contracts without lowering safeguards.
3. Registry integrity and declared per-week concept/language coverage. No matching
   economic rows must produce NULL plus missing-coverage status; matched true
   zeros remain zero. Constant signals warn rather than demand positive interest.
4. Gold count hierarchy and domains for derived fields. Existing Bronze/Silver
   range checks remain; do not add parallel upstream duplicates.
5. GDELT date/topic uniqueness if that is confirmed as the actual source grain;
   existing tests lack it. Article overlap across topics needs lineage, not an
   automatic duplicate-removal rule.
6. Regression fixtures for Sunday/Monday and New Year splits, event-free weeks,
   English/Arabic mappings, unrelated terms and absent-versus-zero scores.
7. Export integration tests: failed dbt/freshness/critical CSV validation cannot
   replace the last published file; reports and table-version lineage must refer
   to the exported snapshot. Reuse the existing Python validation suite.

Do not add a hard-failing outlier-removal test. Keep IQR warnings and review
their source-level evidence. Do not require a particular correlation or p-value
for pipeline acceptance: `test_gold_correlation_summary.sql` currently does so
and references a missing producer; its ownership and scientific acceptance
logic need a separate reviewed correction, not silent omission.

## Impact on previous statistics

An in-memory comparison (no CSV edits or outlier removal) gives:

| Metric, entire exported window | Every exported row | One identical observation per observed date, diagnostic only |
|---|---:|---:|
| Total events sum | 2,211 | 1,312 |
| Protests sum | 1,944 | 1,157 |
| Demonstrations sum | 2,022 | 1,203 |
| Articles sum | 583,181 | 375,040 |
| Pearson events/articles | 0.659463 | 0.643696 |
| Pearson events/average search | 0.377709 | 0.346491 |

The event sum is inflated 68.52% relative to observed-date totals; article totals
are inflated 55.50%. The comparison is not a repaired dataset: the six missing
weeks and source coverage still need investigation. Correlations can change
through unequal weighting; duplicate rows inflate apparent sample size and
invalidate ordinary independent-observation p-values. Positive association can
remain while its strength and uncertainty change.

The statistical notebook's `>=2022-01-01 AND <2025-06-01` filter selects **261
rows but only 173 dates** from this export. Its 260 adjacent-row gaps consist of
88 zero-day gaps, 168 seven-day gaps, three fourteen-day gaps and one twenty-one-day
gap. The notebook explicitly calls 261 rows "261 weeks" and uses `.shift(1)` and
positional lag slices. Consequently a one-row shift is often the same week and
sometimes two or three weeks. Weekly lead/lag, feedback-loop, regression and
significance conclusions require recomputation after valid calendar repair.

The later quarterly reconstruction sums this same weekly Gold table, inheriting
duplicate weighting; the economic association involving quarterly protest totals
may therefore also be affected. The thematic monthly models aggregate ACLED
directly, so the weekly duplication alone does not establish their counts are
wrong. However, they share the incomplete English-only mapping, event-derived
month spines, AI classification uncertainty and disconnected economic targets.
The analysis later joins quarterly-repeated monthly economic indicators and
drops missing months before shifting. Monthly claims such as 0.765 versus 0.584
need independent reproduction at native economic frequency with valid time
alignment, publication timing, dependence-aware uncertainty and confounder
controls. Do not treat any of these predictive associations as causal effects.

Outlier examples to trace, not delete: 2023-10-15 has 70 events and 17,679
articles; 2024-01-28 has 9,815 articles and tone about −3.489; 2024-06-23 has
average search score about 13.111. Verify events, article/topic overlap, query
normalization and source coverage before labeling spikes as errors.

## Proposed implementation files (not yet changed)

| File | Proposed change after approval |
|---|---|
| `models/gold/unified_weekly_indicators.sql` | Explicit continuous Sunday spine; calendar labels from key; governorate reference; registry-based filtered economic feature; source coverage metadata; missingness-preserving joins. |
| `dbt_project.yml` | Explicit approved research bounds/as-of settings and keyword policy; do not substitute data maxima for expected coverage. |
| `seeds/google_trends_terms.csv` (new) | Reviewed bilingual concepts, aliases, languages and themes; distinguish economic and political terms; retain exact raw terms. |
| `models/silver/google_trends.sql` and `models/silver/schema.yml` | Retain theme/language/geography and load metadata; deterministic deduplication; registry relationships replacing stale five-label accepted_values. Reconcile ACLED disorder vocabulary against actual data. |
| `bronze/01_ingest_google_trends.ipynb`, `bronze/01_ingest_acle.ipynb` | Persist batch/load status and times, requested bounds, expected/successful terms/pages, failure states; prevent partial overwrites from publishing incomplete data. |
| `analysis/02_ingest_gdelt_eda.py` / `bronze/01_ingest_gdelt.ipynb` | Establish the authoritative GDELT producer and sheet/API lineage before implementing durable ingestion and completeness metadata; do not guess article counts from volume output. |
| `models/sources.yml` | Preserve existing observation recency checks; distinguish load freshness from event coverage after ingestion metadata exists. |
| `models/gold/schema.yml`, `tests/singular/` | Keep existing uniqueness; add only calendar/reconciliation/mapping/coverage/derived-domain tests absent today. |
| `packages.yml` and package lock (new), summary producer/test references | Declare/lock the already-required dbt packages and resolve missing node ownership so the project can parse; no test exclusions. |
| `run_dbt.py` | Explicit freshness and tested build steps with nonzero failures propagated; record artifacts; safe sandbox target before production. |
| `ml/export_gold_data.py`, `ml/tests/` | Export a consistent validated snapshot into a candidate file, run existing validation, replace the published CSV only on success; provenance sidecar and failure-preservation tests. |
| `analysis/Correlation & Causation Analysis - Events, Searches, Media, Economics.py`, `FINDINGS.md`, `README.md`, `DATA_DICTIONARY.md` | Recompute/revise only after validated data; document actual sample sizes, true calendar lags, source coverage and uncertainty. |

Existing schema generation routes models to literal silver/gold schemas. A
different branch does not isolate warehouse writes. Any approved dry run must
use an explicitly separate catalog or a verified isolated schema configuration.
Production changes require their own reviewed deployment step.

## Remediation order and approval boundary

1. Run Q00–Q10 read-only in an authenticated warehouse session. Retrieve deployed
   Delta versions, ingestion/job history and dbt invocation/test artifacts. Resolve
   per-source date/keyword coverage and explain each missing week and the tail.
2. Agree the historical window versus live monitoring contract, week labeling,
   economic keyword/concept weighting, and source completeness evidence. Preserve
   the original CSV/fingerprint. Do not disable validation or loosen thresholds
   to accept missing history.
3. After approval, implement the smallest calendar/schema/mapping repair and
   required tests on this branch. Resolve package/reference blockers. Build/test
   in an isolated target and compare every weekly aggregate to its source.
4. Repair/backfill confirmed ingestion gaps. Missing records stay unavailable;
   only independently certified empty periods can become real zeros. Complete
   coverage flags/load audit before publishing availability claims.
5. Run existing freshness plus targeted dbt build/tests, then the unchanged
   critical Python validation gate on a snapshot-consistent candidate export.
   Record reports, source versions, dbt invocation and CSV fingerprint. Confirm
   outliers against source records; keep legitimate spikes.
6. Review differences and recompute affected statistics. Update findings and
   dictionary. Model training, production deployment, commits, pushes and merges
   remain outside the approved work so far.

Requested approval: the proposed investigation-led remediation scope above,
starting with isolated calendar/schema/mapping changes after live diagnostic
results are available. Gold transformation logic remains unchanged pending
that approval; this pause is explicitly required by the user's request.
