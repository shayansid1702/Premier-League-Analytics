
import os,json
from datetime import datetime, timezone
import requests
from dotenv import load_dotenv
import pandas as pd

load_dotenv()

API_KEY = os.getenv("PREMIERLYTICS_API_KEY")

BASE_URL = "https://api.premierlytics.com/v1"

headers = {
    "Authorization": f"Bearer {API_KEY}"
}

season_id = "csn_5scye4v3h0a9ea5f629c0sbr0k"

url = f"{BASE_URL}/competition-seasons/{season_id}/standings"

response = requests.get(
    url,
    headers=headers,
    timeout=30
)

print("Status Code:", response.status_code)

if response.status_code != 200:
    print(response.text)
    raise SystemExit(1)

data = response.json()

# Create Bronze directory
os.makedirs("data/bronze", exist_ok=True)

# Generate timestamp
timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

# Save raw API response
file_path = f"data/bronze/standings_{timestamp}.json"

with open(file_path, "w", encoding="utf-8") as file:
    json.dump(data, file, indent=4)

print(f"\nRaw data saved successfully: {file_path}")

print("\nPremier League Standings:\n")

standings = []
for row in data["data"]["rows"]:
    standings.append({
        "Position": row["position"],
        "Team": row["team"]["name"],
        "MP": row["played"],
        "W": row["won"],
        "D": row["drawn"],
        "L": row["lost"],
        "GF": row["goals_for"],
        "GA": row["goals_against"],
        "GD": row["goal_difference"],
        "Points": row["points"]
    })

df = pd.DataFrame(standings)

print(df.to_string(index=False))
import json

print(json.dumps(data["data"]["rows"][0], indent=4))
