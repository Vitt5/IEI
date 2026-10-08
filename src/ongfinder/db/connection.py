from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from ongfinder import config

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


@contextmanager
def get_conn():
    if not config.DATABASE_URL:
        raise RuntimeError("DATABASE_URL no definida. Copia .env.example a .env y rellénalo.")
    with psycopg.connect(config.DATABASE_URL, row_factory=dict_row) as conn:
        yield conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
