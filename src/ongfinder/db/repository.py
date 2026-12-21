from ongfinder.db.connection import get_conn
from ongfinder.models import Entidad, Localidad, Provincia

# Campos de Entidad que se guardan tal cual (los registros traen además localidad y provincia)
_FIELDS = ("nombre", "ambito", "direccion", "codigo_postal", "longitud", "latitud",
           "descripcion", "contacto", "url")


def _sin_tildes(expr: str) -> str:
    """Expresión SQL que pasa a minúsculas y quita las tildes, para comparar sin tenerlas en cuenta.

    Así "valencia" encuentra "València" y "castellon" encuentra "Castelló/Castellón".
    Se hace con translate() para no necesitar la extensión unaccent en la BD.
    """
    return f"translate(lower({expr}), 'áàâäãéèêëíìîïóòôöõúùûüñç', 'aaaaaeeeeiiiiooooouuuunc')"


def upsert_records(records: list[dict], reemplazar_provincias: list[str] | None = None) -> int:
    """Carga registros del esquema global (salida de los extractores) en Provincia/Localidad/Entidad.

    Una entidad ya existente (mismo nombre, localidad y ámbito) se actualiza. Se hace por lotes
    para no pagar un viaje a la BD por fila.

    Con reemplazar_provincias (las provincias de una fuente), antes se borran las entidades de esas
    provincias: así recargar una fuente sustituye sus datos en vez de acumularlos (si la IA cambia
    el ámbito de una entidad, el upsert no la reconocería y quedaría duplicada). Todo va en la misma
    transacción: si algo falla, se conserva lo que había.
    """
    if not records and not reemplazar_provincias:
        return 0
    provincias = sorted({r["provincia"] for r in records})
    with get_conn() as conn:
        with conn.cursor() as cur:
            if reemplazar_provincias:
                cur.execute("""DELETE FROM entidad e USING localidad l, provincia p
                               WHERE e.localidad_codigo = l.codigo AND l.provincia_codigo = p.codigo
                                 AND p.nombre = ANY(%s)""", (list(reemplazar_provincias),))
            if records:
                _insertar(cur, records, provincias)
            if reemplazar_provincias:
                # Localidades y provincias que se han quedado sin entidades
                cur.execute("DELETE FROM localidad l WHERE NOT EXISTS "
                            "(SELECT 1 FROM entidad e WHERE e.localidad_codigo = l.codigo)")
                cur.execute("DELETE FROM provincia p WHERE NOT EXISTS "
                            "(SELECT 1 FROM localidad l WHERE l.provincia_codigo = p.codigo)")
    return len(records)


def _insertar(cur, records: list[dict], provincias: list[str]) -> None:
    """Inserta (o actualiza) provincias, localidades y entidades con el cursor dado."""
    cur.executemany("INSERT INTO provincia (nombre) VALUES (%s) ON CONFLICT (nombre) DO NOTHING",
                    [(p,) for p in provincias])
    prov = {r["nombre"]: r["codigo"] for r in cur.execute(
        "SELECT codigo, nombre FROM provincia WHERE nombre = ANY(%s)", (provincias,))}

    localidades = sorted({(r["localidad"], prov[r["provincia"]]) for r in records})
    cur.executemany("INSERT INTO localidad (nombre, provincia_codigo) VALUES (%s, %s) "
                    "ON CONFLICT (nombre, provincia_codigo) DO NOTHING", localidades)
    loc = {(r["nombre"], r["provincia_codigo"]): r["codigo"] for r in cur.execute(
        """SELECT l.codigo, l.nombre, l.provincia_codigo FROM localidad l
           JOIN unnest(%s::text[], %s::int[]) AS x(nombre, prov)
             ON l.nombre = x.nombre AND l.provincia_codigo = x.prov""",
        ([n for n, _ in localidades], [p for _, p in localidades]))}

    cur.executemany(
        f"""INSERT INTO entidad ({", ".join(_FIELDS)}, localidad_codigo)
            VALUES ({", ".join(f"%({f})s" for f in _FIELDS)}, %(loc)s)
            ON CONFLICT (nombre, localidad_codigo, ambito) DO UPDATE SET
            {", ".join(f"{f} = EXCLUDED.{f}" for f in _FIELDS if f not in ("nombre", "ambito"))}""",
        [{**{f: r.get(f, "") for f in _FIELDS},
          "loc": loc[(r["localidad"], prov[r["provincia"]])]} for r in records])


def upsert_many(entidades: list[Entidad]) -> int:
    """Carga objetos Entidad (salida de los loaders) con la misma lógica que upsert_records."""
    return upsert_records([{**{f: getattr(e, f) for f in _FIELDS},
                            "localidad": e.localidad.nombre, "provincia": e.localidad.provincia.nombre}
                           for e in entidades])


def list_ambitos() -> list[str]:
    """Ámbitos que tienen al menos una entidad, en el orden del enum."""
    with get_conn() as conn:
        rows = conn.execute("SELECT DISTINCT ambito, ambito::text AS valor FROM entidad ORDER BY ambito").fetchall()
    return [r["valor"] for r in rows]


def _entidad(r: dict) -> Entidad:
    provincia = Provincia(r.pop("prov_nombre"), r.pop("prov_codigo"))
    localidad = Localidad(r.pop("loc_nombre"), provincia, r.pop("loc_codigo"))
    return Entidad(localidad=localidad, **r)


def search(ambito: str | None = None, texto: str | None = None,
           centro: tuple[float, float] | None = None,
           radio_km: float | None = None, localidad: str | None = None,
           codigo_postal: str | None = None, provincia: str | None = None,
           zona: tuple[float, float, float, float] | None = None) -> list[Entidad]:
    """Busca entidades por ámbito, texto libre, localidad, código postal, provincia, radio (km)
    y/o zona del mapa (min_lat, min_lon, max_lat, max_lon).

    Los textos (localidad, provincia, texto libre) no distinguen mayúsculas ni tildes.
    """
    params: dict = {}
    where = []
    if ambito:
        where.append("e.ambito = %(ambito)s")
        params["ambito"] = ambito
    if texto:
        t = _sin_tildes("%(t)s")
        where.append(f"({_sin_tildes('e.nombre')} LIKE {t} OR {_sin_tildes('e.descripcion')} LIKE {t} "
                     f"OR {_sin_tildes('l.nombre')} LIKE {t})")
        params["t"] = f"%{texto}%"
    if localidad:
        where.append(f"{_sin_tildes('l.nombre')} LIKE {_sin_tildes('%(loc)s')}")
        params["loc"] = f"%{localidad}%"
    if codigo_postal:
        where.append("e.codigo_postal LIKE %(cp)s")
        params["cp"] = f"{codigo_postal}%"
    if provincia:
        where.append(f"{_sin_tildes('p.nombre')} LIKE {_sin_tildes('%(prov)s')}")
        params["prov"] = f"%{provincia}%"
    if zona:
        params["min_lat"], params["min_lon"], params["max_lat"], params["max_lon"] = zona
        where.append("e.latitud BETWEEN %(min_lat)s AND %(max_lat)s "
                     "AND e.longitud BETWEEN %(min_lon)s AND %(max_lon)s")

    dist = "NULL::float"
    if centro:
        params["clat"], params["clon"] = centro
        # Haversine
        dist = """(6371 * acos(LEAST(1, GREATEST(-1,
            cos(radians(%(clat)s)) * cos(radians(e.latitud)) * cos(radians(e.longitud) - radians(%(clon)s))
            + sin(radians(%(clat)s)) * sin(radians(e.latitud))))))"""
        where.append("e.latitud IS NOT NULL AND e.longitud IS NOT NULL")

    query = f"""SELECT e.cod_entidad, e.nombre, e.ambito::text AS ambito, e.direccion, e.codigo_postal,
                       e.longitud, e.latitud, e.descripcion, e.contacto, e.url,
                       l.codigo AS loc_codigo, l.nombre AS loc_nombre,
                       p.codigo AS prov_codigo, p.nombre AS prov_nombre, {dist} AS distancia_km
                FROM entidad e JOIN localidad l ON l.codigo = e.localidad_codigo
                JOIN provincia p ON p.codigo = l.provincia_codigo"""
    if where:
        query += " WHERE " + " AND ".join(where)
    if centro and radio_km:
        query = f"SELECT * FROM ({query}) t WHERE distancia_km <= %(radio)s"
        params["radio"] = radio_km
    query += " ORDER BY distancia_km" if centro else " ORDER BY nombre"

    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_entidad(r) for r in rows]


def buscar(localidad: str | None = None, codigo_postal: str | None = None,
           provincia: str | None = None, ambito: str | None = None,
           limit: int = 100, offset: int = 0) -> list[Entidad]:
    """Búsqueda del formulario (API): filtros opcionales combinados con AND."""
    return search(ambito, None, localidad=localidad, codigo_postal=codigo_postal,
                  provincia=provincia)[offset:offset + limit]


def buscar_en_zona(min_lat: float, min_lon: float, max_lat: float, max_lon: float,
                   ambito: str | None = None) -> list[Entidad]:
    """Entidades cuyas coordenadas caen dentro del rectángulo visible del mapa."""
    return search(ambito, zona=(min_lat, min_lon, max_lat, max_lon))


def count() -> int:
    with get_conn() as conn:
        return conn.execute("SELECT count(*) AS n FROM entidad").fetchone()["n"]


def contar_por_provincia() -> dict[str, int]:
    """Nº de entidades de cada provincia: {'Barcelona': 3, 'Girona': 2, ...}."""
    with get_conn() as conn:
        filas = conn.execute("""SELECT p.nombre, count(*) AS n FROM entidad e
                                JOIN localidad l ON l.codigo = e.localidad_codigo
                                JOIN provincia p ON p.codigo = l.provincia_codigo
                                GROUP BY p.nombre""").fetchall()
    return {f["nombre"]: f["n"] for f in filas}


def vaciar_almacen() -> int:
    """Borra entidad, localidad y provincia. Devuelve el nº de entidades borradas."""
    n = count()
    with get_conn() as conn:
        conn.execute("TRUNCATE entidad, localidad, provincia RESTART IDENTITY")
    return n
