"""Ejecuta los tres extractores: python3 main.py

Por cada fuente guarda en data/extraidos/:
  <fuente>_origen.json  -> resultado del PASO 1 (el fichero tal cual, pasado a JSON)
  <fuente>.json         -> resultado del PASO 2 (registros en el esquema global)
"""
import sys
from pathlib import Path



sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))


from ongfinder.bots.bot_general import cerrar_bot, completar
from ongfinder.extractors import extractor_canarias, extractor_cat, extractor_cv
from ongfinder.extractors.comun import guardar_json

EXTRACTORES = {"cv": extractor_cv, "canarias": extractor_canarias, "cat": extractor_cat}

try:
    for nombre, extractor in EXTRACTORES.items():
        origen = extractor.leer_fuente()
        guardar_json(origen, f"{nombre}_origen.json")

        globales = [r for r in map(extractor.mapear, origen) if r is not None]

        # coordenadas y CP que le falten a cada registro, sea de la fuente que sea
        globales = completar(globales) # (globales[:5])  para hacer pruebas de solo 5
        guardar_json(globales, f"{nombre}.json")

        print(f"{nombre}: {len(origen)} leídos, {len(globales)} mapeados")
finally:
    cerrar_bot()   # cierra Firefox aunque algo falle a mitad
