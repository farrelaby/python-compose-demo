from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

import pandas as pd
import psycopg

from dotenv import load_dotenv

load_dotenv()


DATABASE_HOST = os.getenv("DATABASE_HOST", "localhost")
DATABASE_PORT = int(os.getenv("DATABASE_PORT", "5432"))
DATABASE_NAME = os.getenv("DATABASE_NAME", "demo")
DATABASE_USER = os.getenv("DATABASE_USER", "demo")
DATABASE_PASSWORD = os.getenv("DATABASE_PASSWORD", "demo")


def _resolve_dir(env_name: str, default_abs: str, fallback_name: str) -> Path:
    env = os.getenv(env_name)
    if env:
        return Path(env)

    default_path = Path(default_abs)
    if default_path.exists():
        return default_path

    project_root = Path(__file__).resolve().parents[1]
    return project_root / fallback_name


INPUT_DIR = _resolve_dir("INPUT_DIR", "../input", "input")
PROCESSED_DIR = _resolve_dir("PROCESSED_DIR", "../processed", "processed")
POLL_SECONDS = int(os.getenv("POLL_SECONDS", "5"))
TABLE_NAME = os.getenv("TABLE_NAME", "people")


def connection_string() -> str:
    return (
        f"postgresql://{DATABASE_USER}:{DATABASE_PASSWORD}"
        f"@{DATABASE_HOST}:{DATABASE_PORT}/{DATABASE_NAME}"
    )


def log(message: str) -> None:
    print(message, flush=True)


def wait_for_database() -> None:
    log(f"Waiting for PostgreSQL at {DATABASE_HOST}:{DATABASE_PORT}...")
    while True:
        try:
            with psycopg.connect(connection_string()) as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT 1")
                    cursor.fetchone()
            log("Connected to PostgreSQL.")
            return
        except Exception as error:  # pragma: no cover - demo worker loop
            log(f"Database not ready yet: {error}")
            time.sleep(2)


def ensure_directories() -> None:
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def ensure_table(connection: psycopg.Connection) -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                source_file TEXT NOT NULL,
                imported_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )


def load_csv(csv_path: Path) -> pd.DataFrame:
    frame = pd.read_csv(csv_path)
    required_columns = {"id", "name"}
    missing_columns = required_columns.difference(frame.columns)
    if missing_columns:
        raise ValueError(
            f"{csv_path.name} is missing columns: {sorted(missing_columns)}"
        )
    return frame.loc[:, ["id", "name"]]


def import_csv(connection: psycopg.Connection, csv_path: Path) -> int:
    frame = load_csv(csv_path)
    rows = [
        (int(row.id), str(row.name), csv_path.name)
        for row in frame.itertuples(index=False)
    ]

    with connection.cursor() as cursor:
        cursor.executemany(
            f"""
            INSERT INTO {TABLE_NAME} (id, name, source_file)
            VALUES (%s, %s, %s)
            ON CONFLICT (id) DO UPDATE SET
                name = EXCLUDED.name,
                source_file = EXCLUDED.source_file,
                imported_at = NOW()
            """,
            rows,
        )

    connection.commit()
    return len(rows)


def move_to_processed(csv_path: Path) -> Path:
    destination = PROCESSED_DIR / csv_path.name
    if destination.exists():
        timestamp = time.strftime("%Y%m%d-%H%M%S")
        destination = PROCESSED_DIR / f"{csv_path.stem}-{timestamp}{csv_path.suffix}"
    shutil.move(str(csv_path), destination)
    return destination


def process_pending_files(connection: psycopg.Connection) -> None:
    for csv_path in sorted(INPUT_DIR.glob("*.csv")):
        log(f"Detected {csv_path.name}")
        try:
            rows_imported = import_csv(connection, csv_path)
            moved_path = move_to_processed(csv_path)
            log(f"Imported {rows_imported} rows from {csv_path.name}")
            log(f"Moved file to {moved_path}")
        except Exception as error:
            connection.rollback()
            log(f"Failed to import {csv_path.name}: {error}")


def main() -> None:
    ensure_directories()
    wait_for_database()

    while True:
        try:
            with psycopg.connect(connection_string()) as connection:
                ensure_table(connection)
                process_pending_files(connection)
        except Exception as error:
            log(f"Worker loop error: {error}")

        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
