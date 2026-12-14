import os
import pandas as pd
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

# Read Silver CSV
df = pd.read_csv("data/silver/player_stats_clean.csv")

# Convert missing values to None so MySQL stores NULL
df = df.astype(object).where(pd.notna(df), None)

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

# ---------------------------------------------------------------------------
# 1. Players dimension
# ---------------------------------------------------------------------------

players_query = """
INSERT INTO players (
    player_id, known_as, first_name, last_name,
    team_id, team_name, team_short_name
)
VALUES (%s, %s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    known_as = VALUES(known_as),
    first_name = VALUES(first_name),
    last_name = VALUES(last_name),
    team_id = VALUES(team_id),
    team_name = VALUES(team_name),
    team_short_name = VALUES(team_short_name),
    updated_at = CURRENT_TIMESTAMP
"""

player_records = [
    tuple(row)
    for row in df[
        [
            "player_id", "known_as", "first_name", "last_name",
            "team_id", "team_name", "team_short_name"
        ]
    ].itertuples(index=False, name=None)
]

cursor.executemany(players_query, player_records)

print(f"Players processed: {len(player_records)}")

# ---------------------------------------------------------------------------
# 2. Player season statistics
# ---------------------------------------------------------------------------

stats_columns = [
    "player_id", "competition_season_id", "team_id", "season",
    "appearances", "starts", "minutes", "goals", "assists",
    "own_goals", "penalties_saved", "penalties_missed",
    "yellow_cards", "red_cards", "saves", "goals_conceded_on_pitch",
    "tackles", "recoveries", "clearances_blocks_interceptions",
    "goals_per_90", "assists_per_90", "saves_per_90", "tackles_per_90",
    "recoveries_per_90", "clearances_blocks_interceptions_per_90",
    "xg", "xa", "xgc", "xg_per_90", "xa_per_90"
]

stats_query = """
INSERT INTO player_stats (
    player_id, competition_season_id, team_id, season,
    appearances, starts, minutes, goals, assists,
    own_goals, penalties_saved, penalties_missed,
    yellow_cards, red_cards, saves, goals_conceded_on_pitch,
    tackles, recoveries, clearances_blocks_interceptions,
    goals_per_90, assists_per_90, saves_per_90, tackles_per_90,
    recoveries_per_90, clearances_blocks_interceptions_per_90,
    xg, xa, xgc, xg_per_90, xa_per_90
)
VALUES (
    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
)
ON DUPLICATE KEY UPDATE
    team_id = VALUES(team_id),
    season = VALUES(season),
    appearances = VALUES(appearances),
    starts = VALUES(starts),
    minutes = VALUES(minutes),
    goals = VALUES(goals),
    assists = VALUES(assists),
    own_goals = VALUES(own_goals),
    penalties_saved = VALUES(penalties_saved),
    penalties_missed = VALUES(penalties_missed),
    yellow_cards = VALUES(yellow_cards),
    red_cards = VALUES(red_cards),
    saves = VALUES(saves),
    goals_conceded_on_pitch = VALUES(goals_conceded_on_pitch),
    tackles = VALUES(tackles),
    recoveries = VALUES(recoveries),
    clearances_blocks_interceptions = VALUES(clearances_blocks_interceptions),
    goals_per_90 = VALUES(goals_per_90),
    assists_per_90 = VALUES(assists_per_90),
    saves_per_90 = VALUES(saves_per_90),
    tackles_per_90 = VALUES(tackles_per_90),
    recoveries_per_90 = VALUES(recoveries_per_90),
    clearances_blocks_interceptions_per_90 = VALUES(clearances_blocks_interceptions_per_90),
    xg = VALUES(xg),
    xa = VALUES(xa),
    xgc = VALUES(xgc),
    xg_per_90 = VALUES(xg_per_90),
    xa_per_90 = VALUES(xa_per_90),
    updated_at = CURRENT_TIMESTAMP
"""

stats_records = [
    tuple(row)
    for row in df[stats_columns].itertuples(index=False, name=None)
]

cursor.executemany(stats_query, stats_records)

connection.commit()

print(f"Player stats processed: {len(stats_records)}")
print("Player statistics loaded successfully!")

cursor.close()
connection.close()
