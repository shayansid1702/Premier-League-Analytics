
import os
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("PREMIERLYTICS_API_KEY")

if not API_KEY:
    raise ValueError("API key not found in .env")

BASE_URL = "https://api.premierlytics.com/v1"

headers = {
    "Authorization": f"Bearer {API_KEY}"
}

url = f"{BASE_URL}/competitions"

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

print("\nAPI Connected Successfully!")
print("\nAvailable competitions:\n")

for competition in data["data"]:
    print(competition)
