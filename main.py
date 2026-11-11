"""Ejecuta los tres extractores y carga el resultado en la BD: python3 main.py

Por cada fuente guarda en data/extraidos/:
  <fuente>_origen.json      -> resultado del PASO 1 (wrapper: el fichero tal cual, pasado a JSON)
  <fuente>.json             -> registros en el esquema global, ya completados por el bot
  <fuente>_descartados.json -> registros que no entran en la BD y el motivo

Por pantalla informa de los registros reparados (y qué se arregló) y de los descartados.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from ongfinder.bots.bot_IA_ambitos import asignar_ambitos
from ongfinder.bots.bot_general import cerrar_bot, completar
from ongfinder.db.connection import init_db
from ongfinder.db.repository import upsert_records
from ongfinder.extractors import extractor_canarias, extractor_cat, extractor_cv
from ongfinder.extractors.comun import guardar_json

EXTRACTORES = {"cv": extractor_cv, "canarias": extractor_canarias, "cat": extractor_cat}

# Nº de registros por fuente que se procesan (bot + BD). Sirve para probar con los datasets
# grandes de ahora sin esperar horas al bot. Poner None para procesarlos todos.
LIMITE_PRUEBAS = 5


def motivo_descarte(registro: dict, prefijos_cp: tuple) -> str | None:
    """Devuelve por qué el registro no puede entrar en la BD, o None si es válido."""
    if registro["ambito"] is None:
        return "sin ámbito"
    cp = registro["codigo_postal"]
    if not cp:
        return "sin código postal"
    if not re.fullmatch(r"\d{5}", cp):
        return f"código postal mal formado ({cp})"
    if not cp.startswith(prefijos_cp):
        return f"código postal de otra comunidad ({cp})"
    return None


def separar_validos(registros: list[dict], prefijos_cp: tuple) -> tuple[list[dict], list[dict]]:
    """Separa los registros que entran en la BD de los descartados (con su motivo, para informar)."""
    validos, descartados = [], []
    for r in registros:
        motivo = motivo_descarte(r, prefijos_cp)
        if motivo:
            descartados.append({**r, "motivo": motivo})
        else:
            validos.append(r)
    return validos, descartados


def completar_e_informar(registros: list[dict]) -> list[dict]:
    """Llama al bot y anota en "reparaciones" los valores que faltaban y ha conseguido rellenar."""
    faltaba = [(r["latitud"] is None, not r["codigo_postal"]) for r in registros]
    registros = completar(registros)
    for r, (sin_coords, sin_cp) in zip(registros, faltaba):
        if sin_coords and r["latitud"] is not None:
            r["reparaciones"].append(f"coordenadas obtenidas por scraping a partir de la dirección "
                                     f"(lat {r['latitud']:.6f}, lon {r['longitud']:.6f})")
        if sin_cp and r["codigo_postal"]:
            r["reparaciones"].append(f"código postal {r['codigo_postal']} obtenido por scraping "
                                     f"a partir de las coordenadas")
    return registros


def informar_reparados(registros: list[dict]) -> None:
    """Muestra por pantalla cada registro reparado y qué se le ha arreglado."""
    for r in registros:
        if r["reparaciones"]:
            print(f"   reparado: {r['nombre']}")
            for reparacion in r["reparaciones"]:
                print(f"      - {reparacion}")


try:
    init_db()   # crea las tablas si no existen (es idempotente)
    for nombre, extractor in EXTRACTORES.items():
        origen = extractor.leer_fuente()
        guardar_json(origen, f"{nombre}_origen.json")

        globales = [r for r in map(extractor.mapear, origen) if r is not None]
        mapeados = len(globales)
        if LIMITE_PRUEBAS is not None:
            globales = globales[:LIMITE_PRUEBAS]

        # La IA pone el ámbito a los registros que no lo traen (hoy, los de Cataluña)
        globales = asignar_ambitos(globales)

        # Sin ámbito no se puede cargar (columna NOT NULL), así que se descarta antes de gastar
        # tiempo en el bot de coordenadas
        con_ambito = [r for r in globales if r["ambito"] is not None]
        sin_ambito = [{**r, "motivo": "sin ámbito"} for r in globales if r["ambito"] is None]

        # coordenadas y CP que le falten a cada registro, sea de la fuente que sea
        con_ambito = completar_e_informar(con_ambito)
        guardar_json(con_ambito, f"{nombre}.json")

        validos, descartados = separar_validos(con_ambito, extractor.PREFIJOS_CP)
        descartados = sin_ambito + descartados
        guardar_json(descartados, f"{nombre}_descartados.json")

        cargados = upsert_records(validos)
        print(f"{nombre}: {len(origen)} leídos, {mapeados} mapeados, {len(globales)} procesados, "
              f"{cargados} cargados en la BD, {len(descartados)} descartados")
        informar_reparados(globales)
        for d in descartados:
            print(f"   descartado: {d['nombre']} -> {d['motivo']}")
finally:
    cerrar_bot()   # cierra Firefox aunque algo falle a mitad
