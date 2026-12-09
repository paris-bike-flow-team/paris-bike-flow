"""Short-lived, read-only PostgreSQL connections shared by dashboard pages."""
import os
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv


def get_database_config():
    """Build Psycopg connection arguments from the selected database target.

    The process environment takes precedence over the repository .env file.
    Local targets use POSTGRES_* and cloud targets use CLOUD_POSTGRES_*.
    The host and port identify the database or its configured proxy endpoint.
    """
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    target = os.getenv("POSTGRES_TARGET", "local").lower()
    if target not in {"local", "cloud"}:
        raise ValueError("POSTGRES_TARGET must be local or cloud")
    prefix = "CLOUD_POSTGRES" if target == "cloud" else "POSTGRES"
    config = {
        "host": os.environ[f"{prefix}_HOST"],
        "port": int(os.environ[f"{prefix}_PORT"]),
        "dbname": os.environ[f"{prefix}_DB"],
        "user": os.environ[f"{prefix}_USER"],
        "password": os.environ[f"{prefix}_PASSWORD"],
        "connect_timeout": 5,
        "application_name": "paris-bike-flow-dashboard",
    }
    if os.getenv(f"{prefix}_SSLMODE"):
        config["sslmode"] = os.environ[f"{prefix}_SSLMODE"]
    return config


def query_frame(query, params=None):
    """Run one parameterized query and return a DataFrame with SQL column names.

    Each call opens a connection with a five-second connection timeout. The
    settings below apply to this transaction. On exit, the context managers
    close the cursor, commit or roll back the transaction, and close the connection.
    """
    with psycopg.connect(**get_database_config()) as conn:
        with conn.cursor() as cursor:
            # Bound query execution to 15 seconds and report timestamps in UTC.
            cursor.execute("SET TRANSACTION READ ONLY")
            cursor.execute("SET LOCAL statement_timeout = '15s'")
            cursor.execute("SET LOCAL TIME ZONE 'UTC'")
            cursor.execute(query, params)
            return pd.DataFrame(cursor.fetchall(), columns=[c.name for c in cursor.description])
