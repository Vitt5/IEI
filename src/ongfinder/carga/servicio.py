"""Proceso de carga del almacén de datos (lo usan la API de carga y main.py).

Es el mismo flujo de la Parte 1 (wrapper -> mapping -> IA -> bot -> filtros -> BD), pero en vez
de escribir por pantalla y preguntar con input(), DEVUELVE un diccionario con el informe, que la
API manda como JSON al front-end (recuadro "Resultados de la carga").

Diferencia con la Parte 1: la carga ya NO vacía la BD. Borrar es una acción aparte
(DELETE /api/almacen); el upsert evita que se dupliquen entidades al cargar dos veces.
"""
import json
import re
from urllib.error import URLError
from urllib.request import urlopen

from ongfinder.bots.bot_IA_ambitos import asignar_ambitos
from ongfinder.bots.bot_general import cerrar_bot, completar
from ongfinder.db.repository import count, upsert_records
from ongfinder.extractors import extractor_canarias, extractor_cat, extractor_cv
from ongfinder.extractors.comun import guardar_json

EXTRACTORES = {"cv": extractor_cv, "canarias": extractor_canarias, "cat": extractor_cat}
NOMBRE_COMUNIDAD = {"cv": "Comunitat Valenciana", "canarias": "Canarias", "cat": "Catalunya"}
WRAPPER_CANARIAS_URL = "http://127.0.0.1:8003/entidades"

# Nº de registros por fuente que se procesan (bot + BD). Sirve para probar con los datasets
# grandes sin esperar horas al bot. Poner None para procesarlos todos.
LIMITE_PRUEBAS = None


class ErrorFuente(Exception):
    """No se han podido obtener los datos de una fuente (p. ej. su wrapper no está arrancado)."""


# ---------------------------------------------------------------------------
# Filtros (iguales que en la Parte 1)
# ---------------------------------------------------------------------------

def motivo_descarte(registro: dict, prefijo_a_provincia: dict) -> str | None:
    """Devuelve por qué el registro no puede entrar en la BD, o None si es válido."""
    if registro["ambito"] is None:
        return "sin ámbito"
    cp = registro["codigo_postal"]
    if not cp:
        return "sin código postal"
    if not re.fullmatch(r"\d{5}", cp):
        return f"código postal mal formado ({cp})"
    provincia_cp = prefijo_a_provincia.get(cp[:2])
    if provincia_cp is None:
        return f"código postal de otra comunidad ({cp})"
    if registro["provincia"] != provincia_cp:
        return (f"código postal {cp} de {provincia_cp}, no coincide con la provincia "
                f"declarada ({registro['provincia']})")
    return None


def separar_validos(registros: list[dict], prefijo_a_provincia: dict) -> tuple[list[dict], list[dict]]:
    """Separa los registros que entran en la BD de los descartados (con su motivo, para informar)."""
    validos, descartados = [], []
    for r in registros:
        motivo = motivo_descarte(r, prefijo_a_provincia)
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


def completar_e_informar(registros: list[dict]) -> list[dict]:
    """Llama al bot y anota en "reparaciones" los valores que faltaban y ha conseguido rellenar."""
    faltaba = [(r["latitud"] is None, not r["codigo_postal"]) for r in registros]
    registros = completar(registros)
    for r, (sin_coords, sin_cp) in zip(registros, faltaba):
        if sin_coords and r["latitud"] is not None:
            r["reparaciones"].append(f"sin coordenadas -> obtenidas por scraping a partir de la dirección "
                                     f"(lat {r['latitud']:.6f}, lon {r['longitud']:.6f})")
        if sin_cp and r["codigo_postal"]:
            r["reparaciones"].append(f"sin código postal -> {r['codigo_postal']} obtenido por scraping "
                                     f"a partir de las coordenadas")
    return registros


# ---------------------------------------------------------------------------
# Proceso de una fuente
# ---------------------------------------------------------------------------

def obtener_origen(nombre: str) -> list[dict]:
    """PASO 1: datos de la fuente tal cual, en JSON.

    Canarias los pide a su wrapper por HTTP; CV y CAT usan extractor.leer_fuente(), que es donde
    cada compañero cambia la lectura del fichero por la llamada a su wrapper.
    """
    try:
        if nombre == "canarias":
            with urlopen(WRAPPER_CANARIAS_URL, timeout=60) as respuesta:
                return json.load(respuesta)
        return EXTRACTORES[nombre].leer_fuente()
    except URLError as e:
        raise ErrorFuente(f"No se pudo conectar con el wrapper de {NOMBRE_COMUNIDAD[nombre]} "
                          f"en {WRAPPER_CANARIAS_URL}. ¿Está arrancado?") from e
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
    globales = asignar_ambitos(globales)
    con_ambito, sin_ambito = separar_por_ambito(globales)
    rechazar(sin_ambito)

    # 4. Bot: coordenadas y CP que falten
    con_ambito = completar_e_informar(con_ambito)
    guardar_json(con_ambito, f"{nombre}.json")

    # 5. Filtro final (CP válido y de la provincia correcta)
    validos, descartados_cp = separar_validos(con_ambito, extractor.PREFIJO_A_PROVINCIA)
    rechazar(descartados_cp)
    for v in validos:
        seguimiento[v["orig_idx"]] = {"estado": "anadido", "nombre": v["nombre"],
                                      "reparaciones": v.get("reparaciones", [])}

    descartados = duplicados_identicos + descartados_mapeo + sin_ambito + descartados_cp
    guardar_json(descartados, f"{nombre}_descartados.json")

    # 6. Carga en la BD
    cargados = upsert_records(validos)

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
