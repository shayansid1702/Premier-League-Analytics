
import os
import requests
import json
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
    "limit": 5
}

response = requests.get(
    url,
    headers=headers,
    params=params,
    timeout=30
)

print("Status Code:", response.status_code)

if response.status_code != 200:
    print(response.text)
    raise SystemExit(1)

data = response.json()

print("\nFixtures API Response:\n")
print(json.dumps(data, indent=4))
