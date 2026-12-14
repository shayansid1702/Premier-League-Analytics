import os
import json
import requests
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("PREMIERLYTICS_API_KEY")
BASE_URL = "https://api.premierlytics.com/v1"
SEASON_ID = os.getenv("SEASON_ID", "csn_5scye4v3h0a9ea5f629c0sbr0k")

headers = {
    "Authorization": f"Bearer {API_KEY}"
}

url = f"{BASE_URL}/competition-seasons/{SEASON_ID}/player-stats"

all_rows = []
cursor = None
page = 0

while True:
    page += 1

    params = {
        "limit": 200,
        "sort": "-goals"
    }

    if cursor:
        params["cursor"] = cursor

    response = requests.get(
        url,
        headers=headers,
        params=params,
        timeout=30
    )

    print(f"Page {page}: status {response.status_code}")

    if response.status_code != 200:
        print(response.text)
        raise SystemExit(1)

    payload = response.json()
    rows = payload.get("data", [])

    all_rows.extend(rows)

    pagination = payload.get("pagination", {})
    cursor = pagination.get("next_cursor")

    print(f"  received {len(rows)} players (total {len(all_rows)})")

    if not pagination.get("has_more") or not cursor:
        break

os.makedirs("data/bronze", exist_ok=True)

timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
file_path = f"data/bronze/player_stats_{timestamp}.json"

with open(file_path, "w", encoding="utf-8") as file:
    json.dump(
        {
            "data": all_rows,
            "meta": {"rows": len(all_rows), "season_id": SEASON_ID}
        },
        file,
        indent=4
    )

print(f"\nPlayer stats saved: {file_path}")
print(f"Total players: {len(all_rows)}")
