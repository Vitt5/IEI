"""Ejecuta el pipeline de integración (ETL): python main.py

Por cada fuente realiza:
  1. Extracción (Wrapper): guarda <fuente>_origen.json (de momento está DENTRO de los extractores --> PRIMERA ENTREGA)
  2. Mapeo Semántico: traduce al esquema global canónico
  3. Enriquecimiento Web: bot_general completa coordenadas y/o códigos postales
  4. Guardado: guarda <fuente>.json con los datos finales
"""
import sys
from pathlib import Path

# Aseguramos que Python encuentre el paquete 'ongfinder' dentro de 'src'
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from ongfinder.bots.bot_general import enriquecer_registros
from ongfinder.extractors import extractor_canarias, extractor_cat, extractor_cv
from ongfinder.extractors.comun import guardar_json

# Límite de registros a procesar con el bot para pruebas rápidas.
# Poner LIMITE_PRUEBAS = None para procesar todos los registros de cada fuente.
LIMITE_PRUEBAS = 2

EXTRACTORES = {
    "cv": extractor_cv,
    "canarias": extractor_canarias,
    "cat": extractor_cat,
}


def main():
    for nombre, extractor in EXTRACTORES.items():
        print(f"\n==========================================")
        print(f"[*] PROCESANDO FUENTE: {nombre.upper()}")
        print(f"==========================================")

        # 1. Extracción en crudo (Wrapper)
        origen = extractor.leer_fuente()
        guardar_json(origen, f"{nombre}_origen.json")
        print(f"[+] Paso 1 (Wrapper): {len(origen)} registros leídos de origen.")

        # 2. Mapeo al Esquema Global Canónico
        globales = [r for r in map(extractor.mapear, origen) if r is not None]
        print(f"[+] Paso 2 (Mapping): {len(globales)} registros válidos mapeados.")

        # 3. Enriquecimiento geográfico con el Bot General
        if nombre in ("cv", "canarias") and globales:
            print(f"[+] Paso 3 (Bot Web): enriqueciendo datos (límite={LIMITE_PRUEBAS})...")
            globales = enriquecer_registros(globales, limite=LIMITE_PRUEBAS)

        # 4. Guardado final de los registros en el esquema global
        guardar_json(globales, f"{nombre}.json")
        print(f"[+] Paso 4: Guardado final en data/extraidos/{nombre}.json")

        print(f"[OK] Fuente {nombre.upper()} finalizada.")


if __name__ == "__main__":
    main()
