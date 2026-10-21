from ongfinder.db.connection import get_conn
from ongfinder.models import Ong

_FIELDS = ("nombre", "ambito", "descripcion", "direccion", "municipio",
           "provincia", "codigo_postal", "lat", "lon", "web", "fuente", "contacto")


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


def clear() -> None:
    """Vacía el almacén de datos (borra todas las ONG)."""
    with get_conn() as conn:
        conn.execute("TRUNCATE ong RESTART IDENTITY")


def count() -> int:
    with get_conn() as conn:
        return conn.execute("SELECT count(*) AS n FROM ong").fetchone()["n"]


def search(ambito: str | None = None, texto: str | None = None,
           centro: tuple[float, float] | None = None,
           radio_km: float | None = None, localidad: str | None = None,
           codigo_postal: str | None = None, provincia: str | None = None) -> list[Ong]:
    """Busca ONG por ámbito, texto libre, localidad, código postal, provincia y/o radio (km)."""
    params: dict = {}
    where = []
    if ambito:
        where.append("ambito = %(ambito)s")
        params["ambito"] = ambito
    if texto:
        where.append("(nombre ILIKE %(t)s OR descripcion ILIKE %(t)s OR municipio ILIKE %(t)s)")
        params["t"] = f"%{texto}%"
    if localidad:
        where.append("municipio ILIKE %(loc)s")
        params["loc"] = f"%{localidad}%"
    if codigo_postal:
        where.append("codigo_postal LIKE %(cp)s")
        params["cp"] = f"{codigo_postal}%"
    if provincia:
        where.append("provincia ILIKE %(prov)s")
        params["prov"] = f"%{provincia}%"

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
