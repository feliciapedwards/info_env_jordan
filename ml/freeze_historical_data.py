"""Save the weeks with ACLED coverage as a separate, fixed study dataset."""
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent / "data"
FIRST_WEEK, LAST_WEEK = "2022-01-02", "2025-07-20"

df = pd.read_csv(DATA / "unified_weekly_indicators.csv")
study = df[df["week_start_date"].str[:10].between(FIRST_WEEK, LAST_WEEK)]
output = DATA / "weekly_historical.csv"
study.to_csv(output, index=False)
print(f"Saved {len(study)} of {len(df)} weeks to {output}")