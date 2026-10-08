from ongfinder.db.connection import get_conn
from ongfinder.models import Ong

_FIELDS = ("nombre", "ambito", "descripcion", "direccion", "municipio",
           "provincia", "lat", "lon", "web", "fuente")


def upsert_many(ongs: list[Ong]) -> int:
    sql = f"""
        INSERT INTO ong ({", ".join(_FIELDS)})
        VALUES ({", ".join("%(" + f + ")s" for f in _FIELDS)})
        ON CONFLICT (nombre, municipio) DO UPDATE SET
        {", ".join(f"{f} = EXCLUDED.{f}" for f in _FIELDS if f not in ("nombre", "municipio"))}
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.executemany(sql, [{f: getattr(o, f) for f in _FIELDS} for o in ongs])
    return len(ongs)


def list_ambitos() -> list[str]:
    with get_conn() as conn:
        rows = conn.execute("SELECT DISTINCT ambito FROM ong ORDER BY ambito").fetchall()
    return [r["ambito"] for r in rows]


def search(ambito: str | None = None, texto: str | None = None,
           centro: tuple[float, float] | None = None,
           radio_km: float | None = None) -> list[Ong]:
    """Busca ONG por ámbito, texto libre y/o radio (km) alrededor de un punto."""
    params: dict = {}
    where = []
    if ambito:
        where.append("ambito = %(ambito)s")
        params["ambito"] = ambito
    if texto:
        where.append("(nombre ILIKE %(t)s OR descripcion ILIKE %(t)s OR municipio ILIKE %(t)s)")
        params["t"] = f"%{texto}%"

    dist = "NULL::float"
    if centro:
        params["clat"], params["clon"] = centro
        # Haversine
        dist = """(6371 * acos(LEAST(1, GREATEST(-1,
            cos(radians(%(clat)s)) * cos(radians(lat)) * cos(radians(lon) - radians(%(clon)s))
            + sin(radians(%(clat)s)) * sin(radians(lat))))))"""
        where.append("lat IS NOT NULL AND lon IS NOT NULL")

    query = f"SELECT *, {dist} AS distancia_km FROM ong"
    if where:
        query += " WHERE " + " AND ".join(where)
    if centro and radio_km:
        query = f"SELECT * FROM ({query}) t WHERE distancia_km <= %(radio)s"
        params["radio"] = radio_km
    query += " ORDER BY distancia_km" if centro else " ORDER BY nombre"

    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
    return [Ong(**r) for r in rows]
