"""Proceso de carga del almacén de datos (lo usan la API de carga y main.py).

Es el mismo flujo de la Parte 1 (wrapper -> mapping -> IA -> bot -> filtros -> BD), pero en vez
de escribir por pantalla y preguntar con input(), DEVUELVE un diccionario con el informe, que la
API manda como JSON al front-end (recuadro "Resultados de la carga").

Diferencia con la Parte 1: la carga ya NO vacía la BD entera. Cada fuente sustituye solo sus
propios datos (las entidades de sus provincias) y las demás fuentes no se tocan; así recargar un
dataset no duplica entidades. Vaciarlo todo es una acción aparte (DELETE /api/almacen).
"""
import re

from ongfinder.bots.bot_IA_ambitos import asignar_ambitos
from ongfinder.bots.bot_general import cerrar_bot, completar
from ongfinder.db.repository import contar_por_provincia, count, upsert_records
from ongfinder.extractors import extractor_canarias, extractor_cat, extractor_cv
from ongfinder.extractors.comun import coordenadas_en_provincia, guardar_json

EXTRACTORES = {"cv": extractor_cv, "canarias": extractor_canarias, "cat": extractor_cat}
NOMBRE_COMUNIDAD = {"cv": "Comunitat Valenciana", "canarias": "Canarias", "cat": "Catalunya"}

# Nº de registros por fuente que se procesan (bot + BD). Sirve para probar con los datasets
# grandes sin esperar horas al bot. Poner None para procesarlos todos.
LIMITE_PRUEBAS = None


class ErrorFuente(Exception):
    """No se han podido obtener los datos de una fuente (p. ej. su wrapper no está arrancado)."""


# ---------------------------------------------------------------------------
# Filtros (iguales que en la Parte 1)
# ---------------------------------------------------------------------------

def motivo_descarte(registro: dict, prefijo_a_provincia: dict, extractor=None) -> str | None:
    """Devuelve por qué el registro no puede entrar en la BD, o None si es válido."""
    if registro["ambito"] is None:
        return "sin ámbito"
    # Las coordenadas son criterio de búsqueda: sin ellas el registro no puede entrar (R5)
    if registro["latitud"] is None or registro["longitud"] is None:
        return "sin coordenadas (no se pudieron obtener a partir de la dirección)"
    if not coordenadas_en_provincia(registro["latitud"], registro["longitud"], registro["provincia"]):
        return (f"coordenadas obtenidas ({registro['latitud']:.5f}, {registro['longitud']:.5f}) "
                f"fuera de la provincia {registro['provincia']}")
    cp = registro["codigo_postal"]
    if not cp:
        return "sin código postal (no se pudo obtener por scraping)"
    if not re.fullmatch(r"\d{5}", cp):
        return f"código postal mal formado ({cp})"
    provincia_cp = prefijo_a_provincia.get(cp[:2])
    if provincia_cp is None:
        return f"código postal de otra comunidad ({cp})"
    if registro["provincia"] != provincia_cp:
        return (f"código postal {cp} de {provincia_cp}, no coincide con la provincia "
                f"declarada ({registro['provincia']})")
    # Comprobación propia de la fuente, si la tiene (Cataluña: CP obtenido de otro municipio)
    comprobar = getattr(extractor, "motivo_descarte_completado", None)
    return comprobar(registro) if comprobar else None


def separar_validos(registros: list[dict], prefijo_a_provincia: dict,
                    extractor=None) -> tuple[list[dict], list[dict]]:
    """Separa los registros que entran en la BD de los descartados (con su motivo, para informar)."""
    validos, descartados = [], []
    for r in registros:
        motivo = motivo_descarte(r, prefijo_a_provincia, extractor)
        if motivo:
            descartados.append({**r, "motivo": motivo})
        else:
            validos.append(r)
    return validos, descartados


def separar_por_ambito(registros: list[dict]) -> tuple[list[dict], list[dict]]:
    """Separa los registros con ámbito de los que no tienen (se descartan antes de pasar por el bot)."""
    con_ambito, sin_ambito = [], []
    for r in registros:
        if r.get("ambito") is not None:
            con_ambito.append(r)
        else:
            sin_ambito.append({**r, "motivo": "sin ámbito"})
    return con_ambito, sin_ambito


def _nombre_original(r: dict) -> str:
    """Nombre del registro tal como viene en la fuente (cada fuente lo llama de una forma)."""
    nom = (r.get("denominacion") or r.get("nombre") or r.get("nom_de_l_entitat") or "").strip()
    if nom:
        return nom
    nif = r.get("nif") or r.get("cif_entitat") or ""
    return f"Entidad sin denominación (NIF: {nif})" if nif else "Entidad sin nombre"


def separar_duplicados_identicos(registros: list[dict]) -> tuple[list[dict], list[dict]]:
    """Separa los registros únicos de los clones 100 % idénticos a uno anterior.

    Cada registro devuelto lleva 'orig_idx' con su posición en la fuente.
    """
    vistos = set()
    unicos, duplicados = [], []
    for idx, r in enumerate(registros):
        clave_exacta = tuple(sorted((k, str(v).strip()) for k, v in r.items()))
        if clave_exacta in vistos:
            duplicados.append({
                **r,
                "nombre": _nombre_original(r),
                "motivo": "registro duplicado idéntico (todos sus datos son iguales a uno anterior)",
                "orig_idx": idx,
            })
        else:
            vistos.add(clave_exacta)
            unicos.append({**r, "orig_idx": idx})
    return unicos, duplicados


def separar_misma_entidad(registros: list[dict]) -> tuple[list[dict], list[dict]]:
    """Separa los registros que, ya en el esquema global, son la misma entidad que uno anterior.

    La BD identifica una entidad por (nombre, localidad, ámbito). Dos filas de la fuente que solo
    se diferencian en campos que no pasan al esquema global (id, tipo de centro, subárea...) acaban
    siendo la misma entidad: se carga la primera y las demás se informan como duplicadas. Así el
    informe cuadra con lo que hay en la BD (G12) y no se hace scraping dos veces.
    """
    vistos: dict[tuple, str] = {}
    unicos, duplicados = [], []
    for r in registros:
        clave = (r["nombre"].strip().lower(), r["localidad"].strip().lower(),
                 r["provincia"], r["ambito"])
        if clave in vistos:
            duplicados.append({**r, "motivo": "registro duplicado: misma entidad (nombre, localidad y "
                                              "ámbito) que otro registro anterior de la fuente"})
        else:
            vistos[clave] = r["nombre"]
            unicos.append(r)
    return unicos, duplicados


def completar_e_informar(registros: list[dict], extractor=None) -> list[dict]:
    """Llama al bot y anota en "reparaciones" los valores que faltaban y ha conseguido rellenar.

    Los campos que la fuente NUNCA trae (extractor.CAMPOS_QUE_NO_TRAE, p. ej. el CP en la CV o
    las coordenadas en Canarias y Cataluña) no son un error del registro: obtenerlos por scraping
    es la transformación normal de esa fuente y no se informa como reparación (G7)."""
    normales = set(getattr(extractor, "CAMPOS_QUE_NO_TRAE", ()))
    faltaba = [(r["latitud"] is None and "coordenadas" not in normales,
                not r["codigo_postal"] and "codigo_postal" not in normales) for r in registros]
    registros = completar(registros)
    for r, (sin_coords, sin_cp) in zip(registros, faltaba):
        if sin_coords and r["latitud"] is not None:
            r["reparaciones"].append(f"sin coordenadas -> obtenidas por scraping a partir de la dirección "
                                     f"(lat {r['latitud']:.6f}, lon {r['longitud']:.6f})")
        origen_cp = r.pop("origen_cp", "las coordenadas")
        if sin_cp and r["codigo_postal"]:
            r["reparaciones"].append(f"sin código postal -> {r['codigo_postal']} obtenido por scraping "
                                     f"a partir de {origen_cp}")
    return registros


# ---------------------------------------------------------------------------
# Proceso de una fuente
# ---------------------------------------------------------------------------

def obtener_origen(nombre: str) -> list[dict]:
    """PASO 1: datos de la fuente tal cual, en JSON.

    Las tres fuentes se piden por HTTP a su wrapper (extractor.leer_fuente()).
    """
    try:
        return EXTRACTORES[nombre].leer_fuente()
    except Exception as e:   # wrapper caído, fichero ilegible, etc.
        raise ErrorFuente(f"No se pudieron leer los datos de {NOMBRE_COMUNIDAD[nombre]}: {e}") from e


def procesar_fuente(nombre: str) -> dict:
    """Ejecuta una fuente completa (wrapper, mapping, IA, bot, filtros y carga en la BD).

    Devuelve el informe de la fuente. "registros" va en el mismo orden que el fichero de origen;
    cada uno es {"estado": "anadido", "nombre", "reparaciones"} o {"estado": "rechazado", "nombre", "motivo"}.
    """
    extractor = EXTRACTORES[nombre]
    origen = obtener_origen(nombre)
    guardar_json(origen, f"{nombre}_origen.json")

    # 1. Clones idénticos
    unicos, duplicados_identicos = separar_duplicados_identicos(origen)

    # Resultado de cada registro, por su posición en la fuente
    seguimiento: dict[int, dict] = {}

    def rechazar(lista: list[dict]) -> None:
        for d in lista:
            if d.get("orig_idx") is not None:
                seguimiento[d["orig_idx"]] = {"estado": "rechazado", "nombre": d["nombre"],
                                              "motivo": d["motivo"]}

    rechazar(duplicados_identicos)

    # 2. Mapping al esquema global (solo los únicos)
    globales, descartados_mapeo = [], []
    for r_orig in unicos:
        r_map = extractor.mapear(r_orig)
        if r_map is not None:
            r_map["orig_idx"] = r_orig["orig_idx"]
            globales.append(r_map)
        else:
            motivo = getattr(extractor, "motivo_descarte_mapeo", lambda r: None)(r_orig)
            descartados_mapeo.append({"nombre": _nombre_original(r_orig),
                                      "motivo": motivo or "descartado en mapeo",
                                      "orig_idx": r_orig["orig_idx"]})
    rechazar(descartados_mapeo)

    mapeados = len(globales)
    if LIMITE_PRUEBAS is not None:
        globales = globales[:LIMITE_PRUEBAS]

    # 3. La IA pone el ámbito a los que no lo traen (Cataluña); sin ámbito no entran
    # En Cataluña el ámbito no viene nunca (lo pone siempre la IA): no se informa como reparación.
    # En Canarias solo falta en 'Varios' sin subárea, y ahí sí es una reparación
    globales = asignar_ambitos(globales,
                               informar="ambito" not in getattr(extractor, "CAMPOS_QUE_NO_TRAE", ()))
    con_ambito, sin_ambito = separar_por_ambito(globales)
    rechazar(sin_ambito)

    # 3b. Filas distintas en la fuente que son la misma entidad en el esquema global
    con_ambito, misma_entidad = separar_misma_entidad(con_ambito)
    rechazar(misma_entidad)

    # 4. Bot: coordenadas y CP que falten
    con_ambito = completar_e_informar(con_ambito, extractor)
    guardar_json(con_ambito, f"{nombre}.json")

    # 5. Filtro final (CP válido y de la provincia correcta)
    validos, descartados_cp = separar_validos(con_ambito, extractor.PREFIJO_A_PROVINCIA, extractor)
    rechazar(descartados_cp)
    for v in validos:
        seguimiento[v["orig_idx"]] = {"estado": "anadido", "nombre": v["nombre"],
                                      "reparaciones": v.get("reparaciones", [])}

    descartados = duplicados_identicos + descartados_mapeo + sin_ambito + misma_entidad + descartados_cp
    guardar_json(descartados, f"{nombre}_descartados.json")

    # 6. Carga en la BD: se borra antes lo que hubiera de esta fuente (sus provincias), en la misma
    # transacción. Los válidos siempre son de estas provincias: el filtro del paso 5 lo exige
    cargados = upsert_records(validos,
                              reemplazar_provincias=list(extractor.PREFIJO_A_PROVINCIA.values()))

    registros = [seguimiento[i] for i in sorted(seguimiento)]
    return {
        "fuente": nombre,
        "comunidad": NOMBRE_COMUNIDAD[nombre],
        "leidos": len(origen),
        "mapeados": mapeados,
        "procesados": len(globales),
        "cargados": cargados,
        "reparados": sum(1 for r in registros if r["estado"] == "anadido" and r["reparaciones"]),
        "descartados": len(descartados),
        "registros": registros,
        "error": None,
    }


def entidades_por_fuente() -> dict[str, int]:
    """Nº de entidades que hay en la BD de cada fuente: {'cv': 9, 'cat': 0, 'canarias': 9}.

    La BD no guarda de qué fuente viene cada entidad (no es parte del esquema global), pero cada
    fuente tiene sus propias provincias, así que se cuenta por ellas."""
    por_provincia = contar_por_provincia()
    return {nombre: sum(por_provincia.get(p, 0) for p in ext.PREFIJO_A_PROVINCIA.values())
            for nombre, ext in EXTRACTORES.items()}


def cargar_fuentes(fuentes: list[str]) -> dict:
    """Carga varias fuentes seguidas y devuelve el informe de todas.

    Si una fuente falla (p. ej. su wrapper no está arrancado) se informa en su "error" y se sigue
    con las demás. El navegador del bot se cierra siempre al terminar.
    """
    informes = []
    try:
        for nombre in dict.fromkeys(fuentes):   # sin repetidas, en el orden pedido
            try:
                informes.append(procesar_fuente(nombre))
            except ErrorFuente as e:
                informes.append({"fuente": nombre, "comunidad": NOMBRE_COMUNIDAD[nombre],
                                 "leidos": 0, "mapeados": 0, "procesados": 0, "cargados": 0,
                                 "reparados": 0, "descartados": 0, "registros": [],
                                 "error": str(e)})
    finally:
        cerrar_bot()
    return {"fuentes": informes, "total_en_bd": count()}
