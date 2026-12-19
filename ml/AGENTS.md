# Jordan Information Environment — Agent Instructions

## Project objective

Investigate relationships between political events, public search behavior, media coverage and economic conditions in Jordan. Develop reproducible predictive models and credible evidence for policy analysis.

## Technology stack

- Databricks and Unity Catalog
- dbt
- Python and SQL
- GitHub
- Harness ML
- MLflow

## Data sources

- ACLED
- Google Trends
- GDELT
- World Bank

## Development environments

- Data extraction: `info_env_jordan/.venv`
- Machine learning: `../harness-ml/.venv`
- Harness workspace: `ml/harness`
- Weekly dataset: `ml/data/unified_weekly_indicators.csv`
- Development branch: `experiment/harness-ml`

## Development rules

- Inspect existing code before implementing changes.
- Reuse existing scripts and configurations where possible.
- Avoid unnecessary dependencies.
- Test all new functionality.
- Explain architectural decisions and assumptions.
- Do not commit or push without user approval.
- Do not modify main directly.
- Never expose or commit credentials.
- Do not commit virtual environments, exported datasets or generated model artifacts.

## Data science rules

- Validate data before training models.
- Investigate missing weeks and missing values.
- Distinguish missing data from zero observations.
- Never remove outliers without justification.
- Use chronological validation for time-series models.
- Prevent future data leakage.
- Maintain an untouched final test dataset.
- Establish simple baselines before advanced models.
- Change one major experimental factor at a time.
- Use MAE as the initial primary forecasting metric.
- Record successful and unsuccessful experiments.
- Do not interpret predictive associations as causal effects.

## Harness ML rules

- Inspect the installed Harness API before using it.
- Use expanding-window cross-validation.
- Avoid stacking or calibration that uses future validation folds.
- Retain experiment configurations and reproducible results.
- Select models based on validation evidence rather than the latest experiment version.

## Current priorities

1. Validate the weekly Gold dataset.
2. Investigate and resolve data quality issues.
3. Perform exploratory data analysis.
4. Engineer leakage-safe forecasting features.
5. Establish persistence and statistical baselines.
6. Run controlled Harness ML experiments.
7. Evaluate and document results.
8. Automate the validated workflow.

## Definition of done

Each implementation must include working code, appropriate tests, documented assumptions, reproducible execution instructions and a summary of remaining limitations.