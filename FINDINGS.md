# Key Research Findings: Jordan Information Environment Project

## Executive Summary

This project analyzed Jordan's information environment (2021-2025) by integrating conflict events (ACLED), online search behavior (Google Trends), media coverage (GDELT), and quarterly economic indicators. Weekly protests, searches, and media coverage were associated mainly because all three rose between October 2023 and January 2024. Economic protests and inflation both fell after 2022, but neither predicts changes in the other. Youth unemployment was lower in quarters with more events, but that rests on three unusual quarters. No forecasting model beat a simple guess, and none of these findings establish causation.

---

## 🔍 Finding #1: Events, Searches, and Media Rose Together During One Major Shock

### Evidence
Weekly data, 186 weeks from 2022-01-02 to 2025-07-20 (Pearson r):

| Relationship | All weeks | Excluding Oct 2023–Jan 2024 (168 weeks) |
|---|---|---|
| **Events ↔ Media coverage** | 0.63 | -0.01 |
| **Events ↔ Searches** | 0.62 | 0.07 |

- **Missing media data**: two weeks (2025-06-15 and 2025-06-22) have no GDELT data and are left out of the media figures.
- **One period accounts for most of the association**: the excluded months were chosen after seeing the spike in the data. Outside October 2023–January 2024, both correlations are close to zero.
- **No evidence that searches lead events**: the events–searches correlation is highest in the same week (0.62). It is 0.57 when searches come a week after events and 0.52 when they come a week before.

### Correction
Earlier versions reported r = 0.29 (searches) and r = 0.66 (media), and said searches lead events by one week. Those results used 261 rows covering only 173 distinct weeks, because some weeks were duplicated. The Google Trends values also differ between the earlier and current exports, so the change in the search figure is not due to duplicates alone. P-values are omitted because weekly observations are not independent.

### Interpretation
Protests, media coverage, and searches were associated mainly because all three rose during the same shock. These data do not show a steady week-to-week relationship, or that searches or media shape protest activity.

### Forecasting Result
Four models were tested on predicting the next week's protest count, scored on 52 weeks. None beat assuming that next week will match this week:

| Forecast | Mean absolute error (protests per week) |
|---|---|
| **Same as this week** | **2.00** |
| Elastic net, protest history | 2.14 |
| Random forest, protest history + searches | 2.18 |
| Random forest, protest history + media | 2.22 |
| Random forest, protest history | 2.28 |

The differences are small and have not been tested for statistical significance. The most recent 26 weeks are held out for a final test.

### Policy Implications
- These results do not support using Google Trends or GDELT as an early warning signal for protests.
- They do not test whether information campaigns or messaging affect protest activity.

---

## 🔍 Finding #2: Economic Protests and Inflation Share a Trend, Not a Predictive Link

> **Rechecked December 2026** using the rebuilt Gold theme tables (January 2022 to June 2025). The original monthly results did not reproduce.

### Evidence: Monthly (42 months)

| Relationship | Originally reported | Rechecked |
|--------------|---------------------|-----------|
| Economic events one month earlier vs inflation | r = 0.765 | r = 0.56 |
| Inflation one month earlier vs economic events | r = 0.584 | r = 0.52 |
| English inflation searches one month earlier vs inflation | r = 0.722 | r = 0.61 |
| Arabic inflation searches one month earlier vs inflation | not tested | r = 0.68 |

Monthly p-values are overstated: each quarterly inflation value is repeated for three months, so 42 months hold about 14 independent readings.

### Evidence: Quarterly (14 quarters, the more reliable test)

| Relationship | r | p |
|--------------|---|---|
| Economic events one quarter earlier vs inflation | 0.78 | 0.002 |
| Inflation one quarter earlier vs economic events | 0.56 | 0.048 |
| **Change in events vs next quarter's change in inflation** | **0.29** | **0.37** |
| **Change in English searches vs next quarter's change in inflation** | **0.26** | **0.42** |

### Interpretation
Economic protests and inflation were both high in 2022 and both fell afterward. That shared trend produces the large correlations. When comparing changes from one quarter to the next, the relationship is weak and not statistically significant, so there is no evidence that protests predict inflation or that inflation predicts protests.

**Data warning**: the Gold table shows 0 economic protests in every quarter from Q2 2024 onward. This may be real, or it may reflect how the AI classifier labeled events during the Gaza war. It should be checked before these counts are used.

### Hypothesis for Future Testing
One possible explanation is that labor protests lead to wage increases or subsidy changes that affect prices. This project does not test that mechanism, and the rechecked data does not support it.

---

## 🔍 Finding #3: Youth Unemployment Was Lower in Busier Quarters, Likely by Coincidence

> **Rechecked December 2026** from the Silver tables (14 quarters, Q1 2022 to Q2 2025). Earlier documents reported both -0.42 and -0.76.

### Evidence

| Test | r | p |
|------|---|---|
| All events vs youth unemployment, same quarter | -0.72 | 0.003 |
| Change in events vs change in youth unemployment | -0.70 | 0.008 |
| Excluding the Gaza war quarters (Q4 2023, Q1 2024) | -0.72 | 0.009 |
| **Excluding the three busiest quarters** | **-0.35** | **0.29** |
| Events one quarter earlier vs youth unemployment | -0.38 | 0.20 |
| Youth unemployment one quarter earlier vs events | +0.25 | 0.41 |
| Economic and labor events only | -0.28 | 0.33 |
| All events vs overall unemployment | +0.06 | 0.85 |

### Interpretation
The three busiest quarters also had the lowest youth unemployment: Q4 2022 (158 events, fuel price protests, 40.8%), Q4 2023 (297 events, Gaza war, 42.4%) and Q1 2024 (149 events, Gaza war, 43.7%). Without those three quarters the relationship disappears. The events in those quarters were driven by fuel prices and the Gaza war, not labor markets; neither measure predicts the other; and protests about economic or labor issues show no clear link. This is most likely a coincidence, not a labor market effect.

### Policy Implications
- **Do not use** this result to argue that unemployment reduces or increases unrest
- Monitor **policy trigger events** (subsidy changes, fuel prices, regional conflict) instead

---

## 🔍 Finding #4: Strong Correlations Came From Shared Trends and Single Events

Most of the large correlations in this project came from two sources:
- **One major event**: the October 2023 to January 2024 spike in weekly events, searches and media coverage
- **Shared trends**: economic protests, inflation and youth unemployment changed together across 2022 to 2025 for different reasons

Once each test compared changes or excluded those periods, the relationships were weak or disappeared. Separating event types by theme is still useful for description, but did not reveal reliable predictive relationships.

---

## 📊 Recommended Use of Gold Tables

### For Economic Prediction Models
**Use**: `info_env_jordan.gold.ml_combined_economic_themes`
- ✅ Combines Theme 1 (Labor) + Theme 2 (Economic Conditions)
- ✅ 44 monthly observations with 50+ features
- ✅ Includes lagged variables (1-3 months) and rolling averages
- ✅ Target variables: unemployment_rate, inflation_rate, gdp_growth (now populated)
- ⚠️ Economic targets change once per quarter; analyze them quarterly
- ⚠️ Economic protest counts are 0 from Q2 2024 onward (see Finding #2)
- ⚠️ August 2025 contains only one day of ACLED data; exclude it

### For Weekly Monitoring
**Use**: `info_env_jordan.gold.unified_weekly_indicators`
- ✅ Weekly grain for historical analysis
- ⚠️ Event counts are not valid after July 2025 (see Limitations)
- ✅ Detects spikes in events, searches, media coverage
- ⚠️ Not validated for early warning (see Finding #1)

### For Policy Analysis
**Use**: Thematic tables by domain:
- `theme_labor_employment` → Wage policy, labor subsidies
- `theme_economic_conditions` → Subsidy policy, cost-of-living relief
- `theme_political_stability` → Governance context (descriptive only)

---

## 🎯 Practical Applications

### 1. **Build a Monitoring Dashboard**
Monitor weekly changes in:
- Google search volume for "inflation", "fuel prices", "unemployment"
- ACLED event counts (economic theme only)
- GDELT media tone

**No alert threshold is recommended**: searches and media coverage did not improve next-week protest forecasts (see Finding #1).

### 2. **Test Whether Inflation Can Be Forecast**
This has not been validated. Candidate lagged features from `ml_combined_economic_themes`:
- Economic event count (lag 1-2 months)
- Inflation searches (lag 1 month)
- Previous inflation rate (lag 1 month)

Compare any model against a simple baseline, such as assuming no change in inflation, and evaluate it quarterly. The rechecked data (Finding #2) gives little reason to expect protest or search features to help.

### 3. **Evaluate Policy Impact**
After implementing a policy (e.g., subsidy reform), compare:
- Pre-intervention average (3 months before)
- Post-intervention average (3 months after)
- Check if protest activity, inflation searches declined

---

## 🛠️ Methodology Notes

### Data Sources
- **ACLED**: 1,325 protest/conflict events (Jordan, 2021-2025)
- **Google Trends**: Weekly search interest for 18 keywords (English + Arabic)
- **GDELT**: 9,340 media event records (global coverage of Jordan)
- **Quarterly economic indicators** (unemployment, youth unemployment, inflation, GDP): `bronze.jordan_econ_metrics_qtr`, described in an analysis notebook as coming from Jordan's Department of Statistics. World Bank annual indicators are also ingested but not used by the dbt models.

### Analysis Approach
1. **Aggregate vs. Thematic**: Tested both; thematic wins
2. **Weekly vs. Quarterly**: Weekly for information environment, quarterly for economics
3. **Granger Causality → Lagged Regression**: Environment limitations forced adaptation
4. **Correlation + Temporal Precedence**: Established correlation

### Gold Layer Architecture
- **Monthly grain, country-level** aggregation
- **Thematic separation** by policy domain
- **Lagged features** (1-3 months) for temporal analysis
- **Combined table** for ML-ready datasets

---

## ⚠️ Limitations

### Statistical & Methodological
- **Correlation ≠ Causation**
- **Small sample size**: Only 44 monthly observations (~4 years), limiting statistical power — especially for thematic subsets with fewer events.
- **Granularity mismatch**: Weekly data (events, searches, media) was combined with quarterly economic indicators. In monthly tables each quarterly value is repeated three times, which overstates monthly significance.
- **No formal confounder control**: External shocks (regional conflict, COVID-19 aftermath, global inflation trends) were not isolated as controls, so some observed relationships may reflect shared external drivers rather than direct causality.

### Data Source Limitations
- **ACLED coverage ends in July 2025**: API access was lost, so no later events were ingested. Zero event counts after the week of 2025-07-27 mean missing data, not an absence of protests. Weekly modeling uses 2022-01-02 to 2025-07-20.
- **ACLED coverage bias**: Event reporting may undercount unrest in rural/remote areas or informal/unreported incidents.
- **Google Trends constraints**: Reflects relative search interest (indexed 0-100), not absolute search volume; keyword selection (18 terms, English + Arabic) may miss emerging narratives or dialectal variation.
- **GDELT noise**: Automated global media monitoring may include indirect or tangential mentions of Jordan, and tone scoring is machine-generated without human validation.
- **Economic indicator reporting lag**: Quarterly economic indicators are often revised retroactively and may not reflect real-time conditions.

### Scope & Generalizability
- **Thematic classification subjectivity**: Labeling events as "economic" vs. "political" involves judgment calls; mixed-motive protests may be misclassified.
- **Country-level aggregation only**: No governorate/sub-national analysis, which may mask important regional heterogeneity in triggers and responses.
- **Time- and context-specific**: Findings are specific to Jordan during 2021-2025 and may not generalize to other countries, regions, or time periods with different media ecosystems or political contexts.

---

## 🧪 Data Pitfalls

| Issue | Why it matters |
|-------|----------------|
| ACLED data ends 2025-08-01 | Later periods show 0 events because of missing data. August 2025 is a partial month. |
| Economic protest counts are 0 from Q2 2024 onward | May be real or a classification change; check before using theme counts. |
| Quarterly economic values repeated monthly | 44 months hold about 15 independent readings. |
| The duplicate-week fix to `unified_weekly_indicators` was made in Databricks first | Earlier results used a table with 88 duplicated weeks; the corrected SQL is now in this branch. |
| The weekly table takes its list of weeks from Google Trends | Weeks without ACLED data appear as 0 events; use the frozen 2022-01-02 to 2025-07-20 dataset. |
| Google Trends scales each term separately (0-100) | Compare a term with itself over time, not English with Arabic or term with term. |
| AI cause labels can change when Silver is rebuilt | A full dbt run may change every theme count; rebuild Gold tables selectively. |
| Excluded months were chosen after seeing the spike | The "without the war" results explain the correlation but were not a planned test. |
| Other open issues | Two weeks lack GDELT data; crowd sizes are partly misread from ACLED tags; the economic data source is not documented in code. |

---

## 🎓 Lessons Learned

1. **Check the grain first.** Confirm one row per week or month before any analysis, and run the dbt tests that already check it.
2. **Don't fill missing data with zeros.** A zero should mean nothing happened, not that no data was collected.
3. **Always compare against a simple baseline.** A model error only means something relative to a naive guess.
4. **Test changes, not just levels.** Two series that both trend down will look related even when they are not.
5. **Check whether a few periods drive the result.** Decide on exclusions before seeing the results.
6. **Correlation and timing do not establish causation.** Use neutral language such as "associated with."
7. **Keep Databricks and GitHub in sync.** Important fixes existed only in Databricks and could have been lost.
8. **Plan for losing a data source.** Losing free ACLED access ended the project's main event feed.
9. **Freeze the dataset before analysis.** A dated copy makes results reproducible.

---

## 📚 Future Research Directions

1. **Incorporate X/Twitter data**: Real-time sentiment, protest organization signals
2. **Governorate-level analysis**: Spatial patterns, regional triggers
3. **Event2Vec embeddings**: Semantic clustering of protest narratives
4. **Non-linear models**: Random forests, XGBoost for interaction effects
5. **Causal inference**: Instrumental variables, diff-in-diff for policy evaluation

---

## 📄 Data Availability

- **Bronze Layer**: Raw API responses (ACLED, Google Trends, GDELT, World Bank)
- **Silver Layer**: Cleaned, deduplicated, standardized tables
- **Gold Layer**: Aggregated, thematic, ML-ready datasets

See `README.md` for table schemas and access instructions.

---

## 🔗 Related Analyses

- **[Analysis](analysis/)**: Full set of notebooks covering statistical tests, lagged regressions, and the end-to-end analysis workflow
- **[Gold Layer Tables](models/gold/)**: dbt transformations, theme definitions

---

**Last Updated**: December 2026  
**Author**: Felicia Edwards  
**Contact**: feliciapedwards@gmail.com  
**Unity Catalog**: `info_env_jordan`
