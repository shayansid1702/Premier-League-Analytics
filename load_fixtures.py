
import pandas as pd
import mysql.connector
from dotenv import load_dotenv
import os

load_dotenv()

# Read Silver CSV
df = pd.read_csv("data/silver/fixtures_clean.csv")

# Convert missing scores to None
df = df.astype(object).where(pd.notna(df), None)

# Connect to MySQL
conn = mysql.connector.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", 3306)),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

cursor = conn.cursor()

# Insert or update fixtures
query = """
INSERT INTO fixtures (
    fixture_id, season, home_team_id, home_team,
    away_team_id, away_team, kickoff_at, status,
    home_score, away_score
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    season = VALUES(season),
    home_team_id = VALUES(home_team_id),
    home_team = VALUES(home_team),
    away_team_id = VALUES(away_team_id),
    away_team = VALUES(away_team),
    kickoff_at = VALUES(kickoff_at),
    status = VALUES(status),
    home_score = VALUES(home_score),
    away_score = VALUES(away_score)
"""

records = [
    tuple(row)
    for row in df[
        [
            "fixture_id", "season", "home_team_id", "home_team",
            "away_team_id", "away_team", "kickoff_at", "status",
            "home_score", "away_score"
        ]
    ].itertuples(index=False, name=None)
]

cursor.executemany(query, records)

conn.commit()

print("Fixtures loaded successfully!")
print("Records processed:", len(records))

cursor.close()
conn.close()
