"""Ejecuta el extractor que se elija en el menú y carga el resultado en la BD: python main.py

Menú: 1 Comunitat Valenciana, 2 Canarias, 3 Catalunya, 4 Todas. Antes de cargar se vacía la BD
unificada, así que en Neon solo queda lo de la ejecución actual.

El proceso de carga está en src/ongfinder/carga/servicio.py (el mismo que usa la API de carga);
aquí solo están el menú y la salida por pantalla.

Por cada fuente guarda en data/extraidos/:
  <fuente>_origen.json      -> resultado del PASO 1 (wrapper: el fichero tal cual, pasado a JSON)
  <fuente>.json             -> registros en el esquema global, ya completados por el bot
  <fuente>_descartados.json -> registros que no entran en la BD y el motivo

Con las opciones 1, 2 y 3 genera además los archivos de la Entrega 1 en entrega1/:
  Informe_XXX.txt (insertados, reparados y rechazados) y Datos_XXX.txt (tablas de la BD).
"""
import sys
from pathlib import Path

# Asegurar codificación UTF-8 en stdout para terminales Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from ongfinder.bots.bot_general import cerrar_bot
from ongfinder.carga.servicio import NOMBRE_COMUNIDAD, procesar_fuente
from ongfinder.db.connection import init_db
from ongfinder.db.repository import vaciar_almacen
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


def imprimir_informe(inf: dict) -> None:
    """Muestra por pantalla el informe que devuelve procesar_fuente()."""
    print(f"\n{'='*75}")
    print(f"Comunidad Autónoma: {inf['comunidad']}")
    print(f"  Datos leídos: {inf['leidos']} | Mapeados: {inf['mapeados']} | Procesados: {inf['procesados']} | "
          f"Cargados en la BD: {inf['cargados']} | Descartados: {inf['descartados']}")
    print(f"{'-'*75}")
    for item in inf["registros"]:   # en el orden en que salieron del origen
        if item["estado"] == "anadido":
            print(f" [✓] Añadido: {item['nombre']}")
            for rep in item["reparaciones"]:
                print(f"       - {rep}")
        else:
            print(f" [✗] Rechazado: {item['nombre']} -> {item['motivo']}")
    print(f"{'='*75}")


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
            informe = procesar_fuente(nombre)
            imprimir_informe(informe)
            if generar_entrega:
                seguimiento = dict(enumerate(informe["registros"]))
                escribir_informe(nombre, NOMBRE_COMUNIDAD[nombre], informe["leidos"], seguimiento)
                exportar_datos(nombre, NOMBRE_COMUNIDAD[nombre])
    finally:
        cerrar_bot()   # cierra Firefox aunque algo falle a mitad
