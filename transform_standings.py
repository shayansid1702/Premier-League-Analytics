
import json
import pandas as pd
import glob
import os

# Find the latest Bronze JSON file
files = glob.glob("data/bronze/standings_*.json")

if not files:
    raise FileNotFoundError("No Bronze standings files found.")

latest_file = max(files, key=os.path.getmtime)

print("Reading:", latest_file)

# Load raw JSON
with open(latest_file, "r", encoding="utf-8") as file:
    data = json.load(file)

# Extract standings rows
rows = data["data"]["rows"]

# Transform into structured records
standings = []

for row in rows:
    standings.append({
        "position": row["position"],
        "team_id": row["team"]["id"],
        "team_name": row["team"]["name"],
        "short_name": row["team"]["short_name"],
        "played": row["played"],
        "won": row["won"],
        "drawn": row["drawn"],
        "lost": row["lost"],
        "goals_for": row["goals_for"],
        "goals_against": row["goals_against"],
        "goal_difference": row["goal_difference"],
        "points": row["points"],
        "form": "-".join(row["form"])
    })

df = pd.DataFrame(standings)

# Save Silver data
os.makedirs("data/silver", exist_ok=True)

output_file = "data/silver/standings_clean.csv"

df.to_csv(output_file, index=False)

print("\nSilver transformation completed!")
print(df.to_string(index=False))
print("\nSaved to:", output_file)
