
import json
import pandas as pd
import glob
import os

# Find the latest Bronze fixtures file
files = glob.glob("data/bronze/fixtures_*.json")

if not files:
    raise FileNotFoundError("No Bronze fixtures file found!")

latest_file = max(files, key=os.path.getmtime)

# Read JSON
with open(latest_file, "r", encoding="utf-8") as file:
    data = json.load(file)

fixtures = data.get("data", [])

# Transform nested JSON into rows
rows = []

for fixture in fixtures:
    rows.append({
        "fixture_id": fixture.get("id"),
        "season": fixture.get("competition_season", {}).get("season"),
        "home_team_id": fixture.get("home_team", {}).get("id"),
        "home_team": fixture.get("home_team", {}).get("name"),
        "away_team_id": fixture.get("away_team", {}).get("id"),
        "away_team": fixture.get("away_team", {}).get("name"),
        "kickoff_at": fixture.get("kickoff_at"),
        "status": fixture.get("status"),
        "home_score": fixture.get("home_score"),
        "away_score": fixture.get("away_score")
    })

df = pd.DataFrame(rows)

# Convert kickoff date and keep it as UTC without an offset so MySQL
# stores the API's UTC kickoff time unchanged (DATETIME has no timezone).
df["kickoff_at"] = pd.to_datetime(df["kickoff_at"], utc=True).dt.tz_localize(None)

# Create Silver directory
os.makedirs("data/silver", exist_ok=True)

# Save clean CSV
output_file = "data/silver/fixtures_clean.csv"
df.to_csv(output_file, index=False)

print("Fixtures transformed successfully!")
print("Total records:", len(df))
print("Columns:", list(df.columns))
print("Saved to:", output_file)

print("\nFirst 5 records:")
print(df.head())
