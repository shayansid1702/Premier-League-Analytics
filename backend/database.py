import mysql.connector

from pipeline.config import Settings


def get_db_connection():
    return mysql.connector.connect(**Settings.from_env().db_config())
