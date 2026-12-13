"""Nukes the database and rebuilds it from scratch.

    uv run python reset_db.py

Runs schema.sql, then seed.sql (shop items), then load_questions.py.
DELETES ALL USER ACCOUNTS. If you only changed the question csvs, run
load_questions.py instead.
"""

import pathlib

import psycopg

import load_questions
from db import database_url

SQL_DIR = pathlib.Path(__file__).parent / "sql"


def rebuild_schema(cursor: psycopg.Cursor) -> None:
    """Drop and recreate tables, then load the shop catalog."""
    for name in ("schema.sql", "seed.sql"):
        cursor.execute((SQL_DIR / name).read_text(encoding="utf-8"))


def reset() -> None:
    with psycopg.connect(database_url()) as connection:
        with connection.cursor() as cursor:
            rebuild_schema(cursor)
    print("schema rebuilt, shop seeded")

    load_questions.load()


if __name__ == "__main__":
    reset()
