from ongfinder.db.connection import get_conn
from ongfinder.models import Ong

def upsert_records(records: list[dict]) -> int:
    """Carga registros del esquema global (salida de los extractores) en Provincia/Localidad/Entidad."""
    with get_conn() as conn:
        for r in records:
            prov = conn.execute(
                """INSERT INTO provincia (nombre) VALUES (%s)
                   ON CONFLICT (nombre) DO UPDATE SET nombre = EXCLUDED.nombre
                   RETURNING codigo""", (r["provincia"],)).fetchone()["codigo"]
            loc = conn.execute(
                """INSERT INTO localidad (nombre, provincia_codigo) VALUES (%s, %s)
                   ON CONFLICT (nombre, provincia_codigo) DO UPDATE SET nombre = EXCLUDED.nombre
                   RETURNING codigo""", (r["localidad"], prov)).fetchone()["codigo"]
            conn.execute(
                """INSERT INTO entidad (nombre, ambito, direccion, codigo_postal, longitud, latitud,
                                        descripcion, contacto, url, fuente, localidad_codigo)
                   VALUES (%(nombre)s, %(ambito)s, %(direccion)s, %(codigo_postal)s, %(longitud)s,
                           %(latitud)s, %(descripcion)s, %(contacto)s, %(url)s, %(fuente)s, %(loc)s)
                   ON CONFLICT (nombre, localidad_codigo, ambito) DO UPDATE SET
                       direccion = EXCLUDED.direccion,
                       codigo_postal = EXCLUDED.codigo_postal, longitud = EXCLUDED.longitud,
                       latitud = EXCLUDED.latitud, descripcion = EXCLUDED.descripcion,
                       contacto = EXCLUDED.contacto, url = EXCLUDED.url, fuente = EXCLUDED.fuente""",
                {**r, "loc": loc})
    return len(records)


def list_ambitos() -> list[str]:
    with get_conn() as conn:
        rows = conn.execute("SELECT DISTINCT ambito FROM entidad ORDER BY ambito").fetchall()
    return [r["ambito"] for r in rows]


def search(ambito: str | None = None, texto: str | None = None,
           centro: tuple[float, float] | None = None,
           radio_km: float | None = None, localidad: str | None = None,
           codigo_postal: str | None = None, provincia: str | None = None) -> list[Ong]:
    """Busca por ámbito, texto libre, localidad, código postal, provincia y/o radio (km)."""
    params: dict = {}
    where = []
    if ambito:
        where.append("e.ambito = %(ambito)s")
        params["ambito"] = ambito
    if texto:
        where.append("(e.nombre ILIKE %(t)s OR e.descripcion ILIKE %(t)s OR l.nombre ILIKE %(t)s)")
        params["t"] = f"%{texto}%"
    if localidad:
        where.append("l.nombre ILIKE %(loc)s")
        params["loc"] = f"%{localidad}%"
    if codigo_postal:
        where.append("e.codigo_postal LIKE %(cp)s")
        params["cp"] = f"{codigo_postal}%"
    if provincia:
        where.append("p.nombre ILIKE %(prov)s")
        params["prov"] = f"%{provincia}%"

    dist = "NULL::float"
    if centro:
        params["clat"], params["clon"] = centro
        # Haversine
        dist = """(6371 * acos(LEAST(1, GREATEST(-1,
            cos(radians(%(clat)s)) * cos(radians(e.latitud)) * cos(radians(e.longitud) - radians(%(clon)s))
            + sin(radians(%(clat)s)) * sin(radians(e.latitud))))))"""
        where.append("e.latitud IS NOT NULL AND e.longitud IS NOT NULL")

    query = f"""SELECT e.cod_entidad AS id, e.nombre, e.ambito, e.descripcion, e.direccion,
                       l.nombre AS municipio, p.nombre AS provincia, e.latitud AS lat,
                       e.longitud AS lon, e.url AS web, e.codigo_postal, e.contacto, e.fuente,
                       {dist} AS distancia_km
                FROM entidad e JOIN localidad l ON l.codigo = e.localidad_codigo
                JOIN provincia p ON p.codigo = l.provincia_codigo"""
    if where:
        query += " WHERE " + " AND ".join(where)
    if centro and radio_km:
        query = f"SELECT * FROM ({query}) t WHERE distancia_km <= %(radio)s"
        params["radio"] = radio_km
    query += " ORDER BY distancia_km" if centro else " ORDER BY e.nombre"

    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
    return [Ong(**r) for r in rows]


def buscar(localidad: str | None = None, codigo_postal: str | None = None,
           provincia: str | None = None, ambito: str | None = None,
           limit: int = 100, offset: int = 0) -> list[Ong]:
    """Búsqueda del formulario (API): filtros opcionales combinados con AND."""
    return search(ambito, None, localidad=localidad, codigo_postal=codigo_postal,
                  provincia=provincia)[offset:offset + limit]


def buscar_en_zona(min_lat: float, min_lon: float, max_lat: float, max_lon: float,
                   ambito: str | None = None) -> list[Ong]:
    """Entidades cuyas coordenadas caen dentro del rectángulo visible del mapa."""
    raise NotImplementedError("Pendiente")


def count() -> int:
    with get_conn() as conn:
        return conn.execute("SELECT count(*) AS n FROM entidad").fetchone()["n"]


def vaciar_almacen() -> int:
    """Borra entidad, localidad y provincia. Devuelve el nº de entidades borradas."""
    n = count()
    with get_conn() as conn:
        conn.execute("TRUNCATE entidad, localidad, provincia RESTART IDENTITY")
    return n
