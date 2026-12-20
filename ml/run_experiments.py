"""Run a baseline and three one-change comparisons on the frozen dataset."""
from pathlib import Path

import pandas as pd
from harness.app.workspace.manager import WorkspaceManager
from harness.ml.config.project import CVConfig

ML = Path(__file__).resolve().parent
TARGET = "next_week_protests"
PROTESTS = ["protests_count", "protests_lag_1", "protests_lag_2", "protests_avg_4"]
SEARCH = ["avg_trend_score", "economic_search_intensity"]
MEDIA = ["total_articles", "avg_media_tone"]
FEATURES = PROTESTS + SEARCH + MEDIA
HOLDOUT_WEEKS = 26   # newest weeks, kept out of every experiment
WARMUP_WEEKS = 104   # history required before the first scored forecast

ws = WorkspaceManager(ML / "harness")
if ws.versions.get_current():
    raise SystemExit("This workspace already has experiments; nothing was changed.")

df = pd.read_csv(ML / "data/weekly_historical.csv", parse_dates=["week_start_date"])
df = df.sort_values("week_start_date").reset_index(drop=True)
protests = df["protests_count"]
df["protests_lag_1"] = protests.shift(1)
df["protests_lag_2"] = protests.shift(2)
df["protests_avg_4"] = protests.rolling(4).mean()
df[TARGET] = protests.shift(-1)
df["week_id"] = df["week_start_date"].dt.strftime("%Y%m%d").astype(int)
# No media tone means GDELT is missing that week, so its zero articles is not real.
df["total_articles"] = df["total_articles"].where(df["avg_media_tone"].notna())
df = df.dropna(subset=[*PROTESTS, TARGET])[["week_id", *FEATURES, TARGET]]
dev = df.iloc[:-HOLDOUT_WEEKS].reset_index(drop=True)
dev.to_parquet(ML / "harness/data/clean/dataset.parquet", index=False)

# Train only on the past, and average models instead of stacking across folds.
project = ws.config.read_project()
project.cv = CVConfig(strategy="expanding_window", fold_column="week_id",
                      min_train_folds=WARMUP_WEEKS)
project.metrics = ["mae", "rmse", "r2"]
ws.config.write_project(project)
ensemble = ws.config.read_ensemble()
ensemble.method = "average"
ws.config.write_ensemble(ensemble)


def forest(features):
    return {"model_type": "random_forest", "features": features,
            "params": {"n_estimators": 100, "min_samples_leaf": 3, "random_state": 42}}


linear = {"model_type": "elastic_net", "features": PROTESTS, "params": {"alpha": 1.0}}
scored = dev.iloc[WARMUP_WEEKS:]
naive = (scored[TARGET] - scored["protests_count"]).abs().mean()
rows = [("-", "same as this week", naive)]


def run(label, kind, hypothesis, params, parent=None):
    result = ws.run_experiment(kind, hypothesis, params, parent=parent)
    if result.models_failed:
        raise SystemExit(f"{label} failed: {result.models_failed[0]}")
    version = ws.versions.get_current()
    rows.append((version, label, result.metrics["mae"]))
    return version


base = run("forest, protests only", "baseline",
           "Recent protest counts help predict next week's count.",
           {"models": {"forecast": forest(PROTESTS)}})
run("linear, protests only", "model", "A simpler model has lower error.",
    {"name": "forecast", **linear}, base)
run("forest + search", "model", "Search interest reduces error.",
    {"name": "forecast", **forest(PROTESTS + SEARCH)}, base)
run("forest + media", "model", "Media coverage reduces error.",
    {"name": "forecast", **forest(PROTESTS + MEDIA)}, base)

print(f"\nWeeks scored: {len(scored)}\n")
print(f"{'version':<9}{'forecast':<26}MAE")
for version, label, mae in sorted(rows, key=lambda row: row[2]):
    print(f"{version:<9}{label:<26}{mae:.2f}")
