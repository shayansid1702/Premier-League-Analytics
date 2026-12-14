
import os
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("PREMIERLYTICS_API_KEY")

BASE_URL = "https://api.premierlytics.com/v1"

headers = {
    "Authorization": f"Bearer {API_KEY}"
}

competition_id = "cmp_4gg3492mhyb57t54gvmzen12sm"

url = f"{BASE_URL}/competitions/{competition_id}/seasons"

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

print("\nAvailable Premier League Seasons:\n")

for season in data["data"]:
    print(season)

