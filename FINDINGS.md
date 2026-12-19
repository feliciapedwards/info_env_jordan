# Key Research Findings: Jordan Information Environment Project

## Executive Summary

This project analyzed Jordan's information environment (2021-2025) by integrating conflict events (ACLED), online search behavior (Google Trends), media coverage (GDELT), and economic indicators (World Bank). Weekly protests, searches, and media coverage were associated mainly because all three rose between October 2023 and January 2024. Economic protests and inflation are also associated in the monthly data, but those results have not yet been rechecked. None of these findings establish causation.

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

## 🔍 Finding #2: Economic Protests Are Associated With Inflation (Not Yet Rechecked)

> **Status**: These monthly results have not been rechecked since the weekly data was corrected. Treat them as preliminary.

### Evidence: Thematic Analysis (Monthly Data)

| Relationship | Correlation | Timing tested |
|--------------|-------------|---------------|
| **Economic events and inflation** | r = 0.765*** | Events earlier |
| **Inflation and economic events** | r = 0.584*** | Inflation earlier |
| **Economic searches and inflation** | r = 0.722*** | Searches earlier |

*(Significance as originally reported: *** p < 0.001)*

### Interpretation
Economic protests, economic searches, and inflation are associated in the monthly data. The larger correlation when events come first does not show that protests cause inflation. With 44 monthly observations, shared trends or outside shocks could produce the same pattern.

### Hypothesis for Future Testing
One possible explanation is that labor protests lead to wage increases or subsidy changes that affect prices. This project does not test that mechanism.

---

## 🔍 Finding #3: Youth Unemployment NEGATIVELY Correlates with Protests

### Evidence
- **Higher youth unemployment → FEWER protests** (r = -0.42, p < 0.05, quarterly data)
- This does not support the "frustrated youth" hypothesis
- **Not yet rechecked**: the quarterly event totals came from the weekly table that contained duplicated weeks

### Possible Explanations
1. **Capacity Theory**: Unemployed youth lack resources (time, money) to organize
2. **Political Triggers**: Protests may be linked to **policy events** (subsidy cuts, corruption), not unemployment levels
3. **Selection Bias**: Protests happen when youth **are employed** (teachers, nurses, public sector) and can afford to strike

### Policy Implications
- **Do not assume** unemployment relief alone prevents unrest
- Focus on **employment quality** (wages, working conditions) over quantity
- Monitor **policy trigger events** (subsidy changes, corruption scandals)

---

## 🔍 Finding #4: Aggregate Quarterly Analysis Missed These Patterns

### What Went Wrong with Quarterly Aggregation
When we analyzed **all events together** at **quarterly** granularity:
- ❌ No clear relationship between protests and economics
- ❌ Missed the monthly association with inflation
- ❌ Overlooked thematic differences

### What Thematic Monthly Analysis Showed (Not Yet Rechecked)
When we separated **economic protests** from **political protests** and used **monthly** data:
- ✅ Stronger correlations appeared
- ⚠️ These correlations do not establish prediction or causation

### Lesson for Practitioners
**Do not mix event types!** Labor strikes ≠ Palestinian solidarity protests ≠ corruption protests. Each has different economic relationships.

---

## 📊 Recommended Use of Gold Tables

### For Economic Prediction Models
**Use**: `info_env_jordan.gold.ml_combined_economic_themes`
- ✅ Combines Theme 1 (Labor) + Theme 2 (Economic Conditions)
- ✅ 44 monthly observations with 50+ features
- ✅ Includes lagged variables (1-3 months) and rolling averages
- ✅ Target variables: unemployment_rate, inflation_rate, gdp_growth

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

Compare any model against a simple baseline, such as assuming no change in inflation.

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
- **World Bank**: Quarterly economic indicators (unemployment, inflation, GDP)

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
- **Granularity mismatch**: Weekly data (events, searches, media) was combined with quarterly World Bank economic indicators, requiring interpolation/aggregation that can distort true lag structure.
- **No formal confounder control**: External shocks (regional conflict, COVID-19 aftermath, global inflation trends) were not isolated as controls, so some observed relationships may reflect shared external drivers rather than direct causality.

### Data Source Limitations
- **ACLED coverage ends in July 2025**: API access was lost, so no later events were ingested. Zero event counts after the week of 2025-07-27 mean missing data, not an absence of protests. Weekly modeling uses 2022-01-02 to 2025-07-20.
- **ACLED coverage bias**: Event reporting may undercount unrest in rural/remote areas or informal/unreported incidents.
- **Google Trends constraints**: Reflects relative search interest (indexed 0-100), not absolute search volume; keyword selection (18 terms, English + Arabic) may miss emerging narratives or dialectal variation.
- **GDELT noise**: Automated global media monitoring may include indirect or tangential mentions of Jordan, and tone scoring is machine-generated without human validation.
- **World Bank reporting lag**: Quarterly economic indicators are often revised retroactively and may not reflect real-time conditions.

### Scope & Generalizability
- **Thematic classification subjectivity**: Labeling events as "economic" vs. "political" involves judgment calls; mixed-motive protests may be misclassified.
- **Country-level aggregation only**: No governorate/sub-national analysis, which may mask important regional heterogeneity in triggers and responses.
- **Time- and context-specific**: Findings are specific to Jordan during 2021-2025 and may not generalize to other countries, regions, or time periods with different media ecosystems or political contexts.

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

**Last Updated**: November 2026  
**Author**: Felicia Edwards  
**Contact**: feliciapedwards@gmail.com  
**Unity Catalog**: `info_env_jordan`
