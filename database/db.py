import mysql.connector
from dotenv import load_dotenv
from pathlib import Path
import os

load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")

def get_db_connection():
    try:
        connection = mysql.connector.connect(
    host=os.getenv("DB_HOST"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME"),
    port=3306,
    use_pure=True
)

        return connection

    except mysql.connector.Error as error:
        print("Database Connection Failed:", error)
        raise