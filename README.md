# Jordan Information Environment Project

For the silver layer acled events, I want to call out that I used ai_classify(). I needed a way to categorize the events, what was causing these events, what was the reason these protests were occuring. ai_classify() didn't correctly classify all of the events correctly, some instances received the incorrect categorization or multiple categorizes. 

## Pipeline

```
Bronze (raw ingestion)  →  Silver (cleaned, dbt)  →  Gold (thematic, monthly, ML-ready)
   ACLED, GDELT,              standardized schemas,       theme_labor_employment
   Google Trends,             AI enrichments,             theme_economic_conditions
   World Bank,                deduplication                ml_combined_economic_themes
   geoBoundaries
```

- **Bronze**: Delta tables, minimal transformation (`info_env_jordan.bronze`)
- **Silver**: dbt models in `models/silver/` (`info_env_jordan.silver`)
- **Gold**: dbt models in `models/gold/`, monthly/country-level, policy-themed (`info_env_jordan.gold`)

<img width="2844" height="1552" alt="image" src="https://github.com/user-attachments/assets/5b0e2e96-e511-4230-933f-4c8031a162c7" />

## The question

**How are protests, media attention, public searches, and economic conditions in Jordan related?** We integrated conflict events (ACLED), Google search trends, media coverage (GDELT), and quarterly economic indicators (2021-2025) to find out.

**The answer so far:** Weekly protests, media coverage, and searches were associated mainly because all three rose between October 2023 and January 2024. Outside that period, the correlations are close to zero. Economic protests, inflation and youth unemployment show strong correlations by level, but these come from shared trends and a few unusual quarters, and none predicts the others. No forecasting model beat a simple guess. None of this establishes causation. Full detail and caveats in [FINDINGS.md](FINDINGS.md).

## Key findings

1. **Events, searches, and media rose together during one major shock** — over 186 weeks, events ↔ media r = 0.63 and events ↔ searches r = 0.62. Excluding October 2023–January 2024, these fall to -0.01 and 0.07. There is no evidence that searches lead events.
2. **No model beat a simple forecast** — assuming next week's protest count matches this week's had a mean absolute error of 2.00, compared with 2.14–2.28 for four models. Adding search or media data did not beat that baseline.
3. **Economic protests and inflation share a trend, not a predictive link** *(rechecked, 14 quarters)* — both fell after 2022 (r = 0.78 by level), but changes in protests do not predict changes in inflation (r = 0.29, p = 0.37). The originally reported 0.765 and 0.584 did not reproduce.
4. **Youth unemployment was lower in busier quarters, likely by coincidence** *(rechecked)* — r = -0.72, but this depends on three quarters driven by fuel prices and the Gaza war (r = -0.35, not significant, without them). Neither predicts the other.

## Known limitations

- ACLED data ends 2025-08-01 because API access was lost; later zero counts are missing data.
- Economic protest counts are 0 from Q2 2024 onward, which may reflect AI classification rather than reality.
- Economic indicators are quarterly; monthly tables repeat each value three times.
- Rebuilding Silver re-runs `ai_classify()` and can change theme counts.

See [FINDINGS.md](FINDINGS.md) for evidence, methodology, data pitfalls, and lessons learned.

## Stack & dbt tests

- **Platform**: Databricks on AWS, Delta Lake (Unity Catalog), Apache Spark
- **Transformation**: dbt, Python, SQL
- **Tests**: 21 dbt data quality checks (not-null, uniqueness, value ranges, accepted values, freshness) plus a singular end-to-end test validating the full Bronze → Silver → Gold pipeline:
  ```bash
  dbt test --select test_end_to_end_pipeline
  dbt test   # run all 21 checks
  ```
  See [tests/README_TESTS.md](tests/README_TESTS.md) for details.

## How to run it

1. **Prerequisites**: Databricks workspace access and permissions on the `info_env_jordan` catalog. API keys for SerpAPI (Google Trends) and ACLED are required — see [SETUP.md](SETUP.md) for credential and dbt CLI setup.
2. **Ingest bronze data**: run the `bronze/01_ingest_*` notebooks.
3. **Transform to silver/gold**: run dbt via the `run_dbt` notebook, or manually (see [SETUP.md](SETUP.md) for CLI commands).
4. **Analyze**: explore results in `analysis/` notebooks, starting with *Jordan Information Environment - Comprehensive Analysis*.

For project structure, data source details, table catalog, and theme-to-policy mapping, see [DATA_DICTIONARY.md](DATA_DICTIONARY.md).

---

**Last Updated**: December 2026 · **Maintainer**: feliciapedwards@gmail.com · **License**: MIT ([LICENSE](LICENSE))
