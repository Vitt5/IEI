from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from ongfinder import config

SCHEMA_FILE = Path(__file__).with_name("schema.sql")
# Número cualquiera que identifica el candado de init_db() en PostgreSQL
_CANDADO_ESQUEMA = 4242001


@contextmanager
def get_conn():
    if not config.DATABASE_URL:
        raise RuntimeError("DATABASE_URL no definida. Copia .env.example a .env y rellénalo.")
    with psycopg.connect(config.DATABASE_URL, row_factory=dict_row) as conn:
        yield conn


def init_db() -> None:
    """Crea las tablas si no existen.

    La API de búsqueda y la de carga la llaman a la vez al arrancar: sin el candado, las dos
    transacciones se bloquean entre sí al alterar la tabla entidad (deadlock). Con él, la segunda
    espera a que termine la primera. El candado se suelta solo al acabar la transacción."""
    with get_conn() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (_CANDADO_ESQUEMA,))
        conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
