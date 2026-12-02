"""Ejecuta el extractor que se elija en el menú y carga el resultado en la BD: python main.py

Menú: 1 Comunitat Valenciana, 2 Canarias, 3 Catalunya, 4 Todas. Antes de cargar se vacía la BD
unificada, así que en Neon solo queda lo de la ejecución actual.

Por cada fuente guarda en data/extraidos/:
  <fuente>_origen.json      -> resultado del PASO 1 (wrapper: el fichero tal cual, pasado a JSON)
  <fuente>.json             -> registros en el esquema global, ya completados por el bot
  <fuente>_descartados.json -> registros que no entran en la BD y el motivo

Por pantalla informa de los registros procesados en orden, indicando si han sido
añadidos con sus reparaciones o rechazados con su motivo.

Con las opciones 1, 2 y 3 genera además los archivos de la Entrega 1 en entrega1/:
  Informe_XXX.txt (insertados, reparados y rechazados) y Datos_XXX.txt (tablas de la BD).
"""
import re
import sys
import json
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

# Asegurar codificación UTF-8 en stdout para terminales Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from ongfinder.bots.bot_IA_ambitos import asignar_ambitos
from ongfinder.bots.bot_general import cerrar_bot, completar
from ongfinder.db.connection import init_db
from ongfinder.db.repository import upsert_records, vaciar_almacen
from ongfinder.entrega import escribir_informe, exportar_datos
from ongfinder.extractors import extractor_canarias, extractor_cat, extractor_cv
from ongfinder.extractors.comun import guardar_json

EXTRACTORES = {"cv": extractor_cv, "canarias": extractor_canarias, "cat": extractor_cat}
WRAPPER_CANARIAS_URL = "http://127.0.0.1:8003/entidades"

NOMBRE_COMUNIDAD = {"cv": "Comunitat Valenciana", "canarias": "Canarias", "cat": "Catalunya"}

# Opciones del menú: número -> (texto que se muestra, fuentes que se ejecutan)
MENU = {
    "1": ("Comunitat Valenciana", ["cv"]),
    "2": ("Canarias", ["canarias"]),
    "3": ("Catalunya", ["cat"]),
    "4": ("Todas", ["cv", "canarias", "cat"]),
}

# Nº de registros por fuente que se procesan (bot + BD). Sirve para probar con los datasets
# grandes de ahora sin esperar horas al bot. Poner None para procesarlos todos.
LIMITE_PRUEBAS = None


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
    """Separa los registros con ámbito válido de los que no tienen (sin ámbito).

    Sin ámbito no se pueden cargar en la BD (columna NOT NULL), por lo que se descartan
    antes de gastar tiempo en el bot de geocodificación.
    """
    con_ambito, sin_ambito = [], []
    for r in registros:
        if r.get("ambito") is not None:
            con_ambito.append(r)
        else:
            sin_ambito.append({**r, "motivo": "sin ámbito"})
    return con_ambito, sin_ambito


def separar_duplicados_identicos(registros: list[dict]) -> tuple[list[dict], list[dict]]:
    """Separa los registros únicos de aquellos que son clones 100% idénticos a uno ya visto.

    Compara todos y cada uno de los campos del registro original.
    Devuelve (unicos, duplicados), donde cada registro incluye 'orig_idx' con su posición original.
    """
    vistos = set()
    unicos, duplicados = [], []

    for idx, r in enumerate(registros):
        clave_exacta = tuple(sorted((k, str(v).strip()) for k, v in r.items()))
        if clave_exacta in vistos:
            nom = (r.get("denominacion") or r.get("nombre") or r.get("nom_de_l_entitat") or "").strip()
            if not nom:
                nif = r.get("nif") or r.get("cif_entitat") or ""
                nom = f"Entidad sin denominación (NIF: {nif})" if nif else "Entidad sin nombre"
            duplicados.append({
                **r,
                "nombre": nom,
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


def llamar_aapi_canarias() -> list[dict]:
    """Pide al wrapper API de Canarias los registros originales de la fuente."""
    try:
        with urlopen(WRAPPER_CANARIAS_URL, timeout=60) as respuesta:
            return json.load(respuesta)
    except URLError as exc:
        raise RuntimeError(
            f"No se pudo conectar con el wrapper de Canarias en {WRAPPER_CANARIAS_URL}. "
            "Comprueba que esté iniciado en otra terminal."
        ) from exc


def procesar_fuente(nombre: str, extractor, generar_entrega: bool = False) -> None:
    """Ejecuta una fuente completa (wrapper, mapping, IA, bot, filtros y carga en la BD) e informa por pantalla.

    Con generar_entrega=True crea además Informe_XXX.txt y Datos_XXX.txt en entrega1/.
    """
    # Canarias obtiene los datos por HTTP desde su wrapper; las demás fuentes
    # siguen leyendo directamente desde sus extractores.
    origen = llamar_aapi_canarias() if nombre == "canarias" else extractor.leer_fuente()
    guardar_json(origen, f"{nombre}_origen.json")

    # 1. Separar registros idénticos (clones con todos los datos iguales a uno previo)
    unicos, duplicados_identicos = separar_duplicados_identicos(origen)

    # Diccionario para rastrear el resultado de cada registro por su índice original
    seguimiento: dict[int, dict] = {}
    for d in duplicados_identicos:
        seguimiento[d["orig_idx"]] = {"estado": "rechazado", "nombre": d["nombre"], "motivo": d["motivo"]}

    globales = []
    descartados_mapeo = []

    # 2. Mapear solo los registros únicos
    for r_orig in unicos:
        idx = r_orig["orig_idx"]
        r_map = extractor.mapear(r_orig)
        if r_map is not None:
            r_map["orig_idx"] = idx
            globales.append(r_map)
        else:
            motivo = getattr(extractor, "motivo_descarte_mapeo", lambda r: "descartado en mapeo")(r_orig)
            nom = (r_orig.get("denominacion") or r_orig.get("nombre") or r_orig.get("nom_de_l_entitat") or "").strip()
            if not nom:
                nif = r_orig.get("nif") or r_orig.get("cif_entitat") or ""
                nom = f"Entidad sin denominación (NIF: {nif})" if nif else "Entidad sin nombre"
            descarte = {"nombre": nom, "motivo": motivo, "orig_idx": idx}
            descartados_mapeo.append(descarte)
            seguimiento[idx] = {"estado": "rechazado", "nombre": nom, "motivo": motivo}

    mapeados = len(globales)
    if LIMITE_PRUEBAS is not None:
        globales = globales[:LIMITE_PRUEBAS]

    # La IA pone el ámbito a los registros que no lo traen (los de Cataluña)
    globales = asignar_ambitos(globales)

    # 3. Separar los registros con ámbito válido de los rechazados por no tenerlo
    con_ambito, sin_ambito = separar_por_ambito(globales)
    for d in sin_ambito:
        idx = d.get("orig_idx")
        if idx is not None:
            seguimiento[idx] = {"estado": "rechazado", "nombre": d["nombre"], "motivo": d["motivo"]}

    # Coordenadas y CP que le falten a cada registro, sea de la fuente que sea
    con_ambito = completar_e_informar(con_ambito)
    guardar_json(con_ambito, f"{nombre}.json")

    validos, descartados_cp = separar_validos(con_ambito, extractor.PREFIJO_A_PROVINCIA)
    for d in descartados_cp:
        idx = d.get("orig_idx")
        if idx is not None:
            seguimiento[idx] = {"estado": "rechazado", "nombre": d["nombre"], "motivo": d["motivo"]}

    for v in validos:
        idx = v.get("orig_idx")
        if idx is not None:
            seguimiento[idx] = {
                "estado": "anadido",
                "nombre": v["nombre"],
                "reparaciones": v.get("reparaciones", []),
            }

    descartados = duplicados_identicos + descartados_mapeo + sin_ambito + descartados_cp
    guardar_json(descartados, f"{nombre}_descartados.json")

    cargados = upsert_records(validos)

    print(f"\n{'='*75}")
    print(f"Comunidad Autónoma: {NOMBRE_COMUNIDAD[nombre]}")
    print(f"  Datos leídos: {len(origen)} | Mapeados: {mapeados} | Procesados: {len(globales)} | "
          f"Cargados en la BD: {cargados} | Descartados: {len(descartados)}")
    print(f"{'-'*75}")

    # Listar los datos en el orden en que salieron del origen
    for idx in range(len(origen)):
        if idx not in seguimiento:
            continue
        item = seguimiento[idx]
        if item["estado"] == "anadido":
            print(f" [✓] Añadido: {item['nombre']}")
            for rep in item.get("reparaciones", []):
                print(f"       - {rep}")
        else:
            print(f" [✗] Rechazado: {item['nombre']} -> {item['motivo']}")
    print(f"{'='*75}")

    if generar_entrega:
        escribir_informe(nombre, NOMBRE_COMUNIDAD[nombre], len(origen), seguimiento)
        exportar_datos(nombre, NOMBRE_COMUNIDAD[nombre])


def elegir_fuentes() -> list[str]:
    """Muestra el menú y devuelve las fuentes a ejecutar. Repite la pregunta si la opción no existe."""
    print("\n¿Qué extractor quieres ejecutar?")
    for opcion, (texto, _) in MENU.items():
        print(f"  {opcion} - {texto}")
    while True:
        opcion = input("Opción: ").strip()
        if opcion in MENU:
            return MENU[opcion][1]
        print(f"Opción no válida. Escribe uno de estos números: {', '.join(MENU)}")


if __name__ == "__main__":
    fuentes = elegir_fuentes()
    try:
        init_db()   # crea las tablas si no existen (es idempotente)

        # La BD solo debe contener lo de esta ejecución: se vacía antes de cargar
        borradas = vaciar_almacen()
        print(f"\nBD unificada vaciada ({borradas} entidades borradas de la ejecución anterior)")

        # Los archivos de la entrega se piden por extractor y desde una BD vacía:
        # solo se generan con las opciones 1, 2 y 3 (una sola fuente), no con "4 - Todas"
        generar_entrega = len(fuentes) == 1
        for nombre in fuentes:
            procesar_fuente(nombre, EXTRACTORES[nombre], generar_entrega)
    finally:
        cerrar_bot()   # cierra Firefox aunque algo falle a mitad
