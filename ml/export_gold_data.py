import os
import csv
from pathlib import Path
from databricks import sql
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

OUTPUT = ROOT / "ml/data/unified_weekly_indicators.csv"
OUTPUT.parent.mkdir(parents=True, exist_ok=True)

QUERY = """
SELECT
    week_start_date,
    total_events,
    protests_count,
    demonstrations_count,
    total_articles,
    avg_media_tone,
    avg_trend_score,
    economic_search_intensity
FROM info_env_jordan.gold.unified_weekly_indicators
WHERE week_start_date <= DATE_SUB(CURRENT_DATE(), 7)
ORDER BY week_start_date
"""

with sql.connect(
    server_hostname=os.environ["DBT_DATABRICKS_HOST"],
    http_path=os.environ["DBT_DATABRICKS_HTTP_PATH"],
    auth_type="databricks-oauth"
) as connection:

    with connection.cursor() as cursor:
        cursor.execute(QUERY)

        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchall()

if not rows:
    raise ValueError("No data returned from Databricks")

# Write to temporary file before replacing existing data
temp_file = OUTPUT.with_suffix(".tmp")

with temp_file.open("w", newline="") as file:
    writer = csv.writer(file)
    writer.writerow(columns)
    writer.writerows(rows)

temp_file.replace(OUTPUT)

print(f"Successfully exported {len(rows)} rows")
print(f"Dataset saved to: {OUTPUT}")
