import json
import glob
import os
import pandas as pd

# Find the latest Bronze player stats file
files = glob.glob("data/bronze/player_stats_*.json")

if not files:
    raise FileNotFoundError("No Bronze player stats files found.")

latest_file = max(files, key=os.path.getmtime)

print("Reading:", latest_file)

with open(latest_file, "r", encoding="utf-8") as file:
    data = json.load(file)

rows = []

for item in data.get("data", []):
    player = item.get("player", {})
    team = item.get("team", {}) or {}
    season = item.get("competition_season", {})

    # The API returns a list of xG providers; prefer FPL, else the first one.
    xg_list = item.get("xg") or []
    xg = next(
        (entry for entry in xg_list if entry.get("provider") == "fpl"),
        xg_list[0] if xg_list else {}
    )

    rows.append({
        "player_id": player.get("id"),
        "known_as": player.get("known_as"),
        "first_name": player.get("first_name"),
        "last_name": player.get("last_name"),
        "team_id": team.get("id"),
        "team_name": team.get("name"),
        "team_short_name": team.get("short_name"),
        "competition_season_id": season.get("id"),
        "season": season.get("season"),
        "appearances": item.get("appearances"),
        "starts": item.get("starts"),
        "minutes": item.get("minutes"),
        "goals": item.get("goals"),
        "assists": item.get("assists"),
        "own_goals": item.get("own_goals"),
        "penalties_saved": item.get("penalties_saved"),
        "penalties_missed": item.get("penalties_missed"),
        "yellow_cards": item.get("yellow_cards"),
        "red_cards": item.get("red_cards"),
        "saves": item.get("saves"),
        "goals_conceded_on_pitch": item.get("goals_conceded_on_pitch"),
        "tackles": item.get("tackles"),
        "recoveries": item.get("recoveries"),
        "clearances_blocks_interceptions": item.get("clearances_blocks_interceptions"),
        "goals_per_90": item.get("goals_per_90"),
        "assists_per_90": item.get("assists_per_90"),
        "saves_per_90": item.get("saves_per_90"),
        "tackles_per_90": item.get("tackles_per_90"),
        "recoveries_per_90": item.get("recoveries_per_90"),
        "clearances_blocks_interceptions_per_90": item.get("clearances_blocks_interceptions_per_90"),
        "xg": xg.get("expected_goals"),
        "xa": xg.get("expected_assists"),
        "xgc": xg.get("expected_goals_conceded"),
        "xg_per_90": xg.get("expected_goals_per_90"),
        "xa_per_90": xg.get("expected_assists_per_90")
    })

df = pd.DataFrame(rows)

# Drop duplicate player rows (same player can appear once per season)
df = df.drop_duplicates(subset=["player_id", "competition_season_id"])

os.makedirs("data/silver", exist_ok=True)

output_file = "data/silver/player_stats_clean.csv"
df.to_csv(output_file, index=False)

print("\nPlayer stats transformation completed!")
print("Total records:", len(df))
print("Columns:", list(df.columns))
print("Saved to:", output_file)
print("\nTop scorers:")
print(
    df.sort_values("goals", ascending=False)
      .head(10)[["known_as", "team_name", "goals", "assists", "xg"]]
      .to_string(index=False)
)
