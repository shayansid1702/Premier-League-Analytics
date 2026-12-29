
import os
import json
import requests
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("PREMIERLYTICS_API_KEY")
BASE_URL = "https://api.premierlytics.com/v1"
SEASON_ID = "csn_5scye4v3h0a9ea5f629c0sbr0k"
PAGE_LIMIT = 100

headers = {
    "Authorization": f"Bearer {API_KEY}"
}

url = f"{BASE_URL}/fixtures"

all_fixtures = []
cursor = None
seen_cursors = set()
page = 1
meta = {}
pagination = {}

while True:
    params = {
        "competition_season_id": SEASON_ID,
        "limit": PAGE_LIMIT
    }

    if cursor:
        params["cursor"] = cursor

    response = requests.get(
        url,
        headers=headers,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    payload = response.json()
    batch = payload.get("data", [])
    all_fixtures.extend(batch)

    meta = payload.get("meta", meta)
    pagination = payload.get("pagination", {})

    print(f"Page {page}: received {len(batch)} fixtures")

    if not pagination.get("has_more") or not pagination.get("next_cursor"):
        break

    next_cursor = pagination["next_cursor"]

    if next_cursor in seen_cursors:
        print("Repeated cursor returned by API; stopping pagination.")
        break

    seen_cursors.add(next_cursor)
    cursor = next_cursor
    page += 1

data = {
    "data": all_fixtures,
    "pagination": {
        "limit": pagination.get("limit", PAGE_LIMIT),
        "next_cursor": None,
        "has_more": False
    },
    "meta": meta
}

os.makedirs("data/bronze", exist_ok=True)

timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
file_path = f"data/bronze/fixtures_{timestamp}.json"

with open(file_path, "w", encoding="utf-8") as file:
    json.dump(data, file, indent=4)

print("Fixtures extracted successfully!")
print("Fixtures received:", len(all_fixtures))
print("Saved to:", file_path)
print("Has more:", data.get("pagination", {}).get("has_more"))
