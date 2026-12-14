
import os
import pandas as pd
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

# Read Silver CSV
df = pd.read_csv("data/silver/standings_clean.csv")

# Connect to MySQL
connection = mysql.connector.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", 3306)),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

cursor = connection.cursor()

print("MySQL Connected Successfully!")

# Insert or update standings
query = """
INSERT INTO standings (
    position, team_id, team_name, short_name,
    played, won, drawn, lost,
    goals_for, goals_against, goal_difference,
    points, form
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    position = VALUES(position),
    team_name = VALUES(team_name),
    short_name = VALUES(short_name),
    played = VALUES(played),
    won = VALUES(won),
    drawn = VALUES(drawn),
    lost = VALUES(lost),
    goals_for = VALUES(goals_for),
    goals_against = VALUES(goals_against),
    goal_difference = VALUES(goal_difference),
    points = VALUES(points),
    form = VALUES(form),
    updated_at = CURRENT_TIMESTAMP
"""

records = [
    tuple(row)
    for row in df.itertuples(index=False, name=None)
]

cursor.executemany(query, records)

connection.commit()

print(f"Successfully loaded {len(records)} teams into MySQL!")

cursor.close()
connection.close()
