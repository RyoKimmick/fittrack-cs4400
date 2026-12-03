import os
import mysql.connector
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()


def get_mysql_connection(use_database=True):
    """Return a live MySQL connection using credentials from .env."""
    config = {
        "host": os.getenv("MYSQL_HOST", "localhost"),
        "user": os.getenv("MYSQL_USER", "root"),
        "password": os.getenv("MYSQL_PASSWORD", ""),
    }
    if use_database:
        config["database"] = os.getenv("MYSQL_DATABASE", "fittrack")
    return mysql.connector.connect(**config)


def get_mongo_db():
    """Return the MongoDB database object using settings from .env."""
    uri = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
    db_name = os.getenv("MONGO_DB", "fittrack_nosql")
    client = MongoClient(uri, serverSelectionTimeoutMS=3000)
    return client[db_name]


if __name__ == "__main__":
    # 1. Test MySQL server connection (before the fittrack database is created)
    try:
        conn = get_mysql_connection(use_database=False)
        print("MySQL connected successfully! Server version:", conn.get_server_info())
        conn.close()
    except Exception as e:
        print("MySQL connection failed:", e)

    # 2. Test MongoDB server connection
    try:
        db = get_mongo_db()
        db.command("ping")
        print("MongoDB connected successfully! Target DB:", db.name)
    except Exception as e:
        print("MongoDB connection failed:", e)