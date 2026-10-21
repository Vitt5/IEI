from ongfinder.db.connection import get_conn
from ongfinder.models import Entidad, Localidad, Provincia

_FIELDS = ("nombre", "ambito", "direccion", "codigo_postal", "longitud", "latitud",
           "descripcion", "contacto", "url")

_SELECT = """
    SELECT e.cod_entidad, e.nombre, e.ambito::text AS ambito, coalesce(e.direccion, '') AS direccion,
           coalesce(e.codigo_postal, '') AS codigo_postal, e.longitud::float AS longitud,
           e.latitud::float AS latitud, coalesce(e.descripcion, '') AS descripcion,
           coalesce(e.contacto, '') AS contacto, coalesce(e.url, '') AS url,
           l.codigo AS loc_codigo, l.nombre AS loc_nombre, p.codigo AS prov_codigo, p.nombre AS prov_nombre,
           {dist} AS distancia_km
    FROM entidad e
    JOIN localidad l ON l.codigo = e.localidad_codigo
    JOIN provincia p ON p.codigo = l.provincia_codigo
"""


def _entidad(r: dict) -> Entidad:
    provincia = Provincia(r.pop("prov_codigo"), r.pop("prov_nombre"))
    localidad = Localidad(r.pop("loc_codigo"), r.pop("loc_nombre"), provincia)
    return Entidad(localidad=localidad, **r)


def upsert_many(entidades: list[Entidad]) -> int:
    """Inserta provincias y localidades nuevas y crea o actualiza las entidades (por cod_entidad)."""
    if not entidades:
        return 0
    localidades = {e.localidad.codigo: e.localidad for e in entidades}
    provincias = {l.provincia.codigo: l.provincia for l in localidades.values()}
    sql_entidad = f"""
        INSERT INTO entidad (cod_entidad, localidad_codigo, {", ".join(_FIELDS)})
        VALUES (%(cod_entidad)s, %(localidad_codigo)s,
                {", ".join("%(" + f + ")s" + ("::ambito_enum" if f == "ambito" else "") for f in _FIELDS)})
        ON CONFLICT (cod_entidad) DO UPDATE SET
        localidad_codigo = EXCLUDED.localidad_codigo, {", ".join(f"{f} = EXCLUDED.{f}" for f in _FIELDS)}
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO provincia (codigo, nombre) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                            [(p.codigo, p.nombre) for p in provincias.values()])
            cur.executemany("INSERT INTO localidad (codigo, nombre, provincia_codigo) VALUES (%s, %s, %s) "
                            "ON CONFLICT DO NOTHING",
                            [(l.codigo, l.nombre, l.provincia.codigo) for l in localidades.values()])
            # Los textos vacíos se guardan como NULL
            cur.executemany(sql_entidad, [{"cod_entidad": e.cod_entidad, "localidad_codigo": e.localidad.codigo,
                                           **{f: getattr(e, f) if getattr(e, f) != "" else None for f in _FIELDS}}
                                          for e in entidades])
    return len(entidades)


def list_ambitos() -> list[str]:
    """Ámbitos que tienen al menos una entidad, en el orden del enum."""
    with get_conn() as conn:
        rows = conn.execute("SELECT DISTINCT ambito, ambito::text AS valor FROM entidad ORDER BY ambito").fetchall()
    return [r["valor"] for r in rows]


def clear() -> None:
    """Vacía el almacén de datos (borra entidades, localidades y provincias)."""
    with get_conn() as conn:
        conn.execute("TRUNCATE entidad, localidad, provincia")


def count() -> int:
    with get_conn() as conn:
        return conn.execute("SELECT count(*) AS n FROM entidad").fetchone()["n"]


def search(ambito: str | None = None, texto: str | None = None,
           centro: tuple[float, float] | None = None,
           radio_km: float | None = None, localidad: str | None = None,
           codigo_postal: str | None = None, provincia: str | None = None) -> list[Entidad]:
    """Busca entidades por ámbito, texto libre, localidad, código postal, provincia y/o radio (km)."""
    params: dict = {}
    where = []
    if ambito:
        where.append("e.ambito = %(ambito)s::ambito_enum")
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

    query = _SELECT.format(dist=dist)
    if where:
        query += " WHERE " + " AND ".join(where)
    if centro and radio_km:
        query = f"SELECT * FROM ({query}) t WHERE distancia_km <= %(radio)s"
        params["radio"] = radio_km
    query += " ORDER BY distancia_km" if centro else " ORDER BY nombre"

    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_entidad(r) for r in rows]
