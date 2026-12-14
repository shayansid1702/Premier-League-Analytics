
import os
import json
import requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("PREMIERLYTICS_API_KEY")
BASE_URL = "https://api.premierlytics.com/v1"
SEASON_ID = "csn_5scye4v3h0a9ea5f629c0sbr0k"

headers = {
    "Authorization": f"Bearer {API_KEY}"
}

url = f"{BASE_URL}/fixtures"

params = {
    "competition_season_id": SEASON_ID,
    "limit": 100
}

response = requests.get(
    url,
    headers=headers,
    params=params,
    timeout=30
)

response.raise_for_status()

data = response.json()

os.makedirs("data/bronze", exist_ok=True)

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
file_path = f"data/bronze/fixtures_{timestamp}.json"

with open(file_path, "w", encoding="utf-8") as file:
    json.dump(data, file, indent=4)

print("Fixtures extracted successfully!")
print("Fixtures received:", len(data.get("data", [])))
print("Saved to:", file_path)
print("Has more:", data.get("pagination", {}).get("has_more"))
