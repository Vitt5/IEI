"""Genera los datos del informe de carga de la entrega final (informe-carga-M12-02.pdf).

Uso (desde la raíz del proyecto, con `python main.py` arrancado en otra terminal, porque la carga
pide los datos a los wrappers como en la demo):

    python scripts/informe_carga.py              # las tres fuentes: cv, canarias, cat
    python scripts/informe_carga.py cat          # solo una (o varias) fuentes

Para CADA fuente, por separado:
  1. vacía el almacén (la rúbrica evalúa cada carga sobre la BD vacía, G11);
  2. ejecuta la carga completa, igual que el botón de carga.html (wrapper -> mapeo -> IA ->
     scraper con Selenium -> filtros -> BD);
  3. guarda el informe (correctos, reparados con error y acción, rechazados con motivo) y el
     volcado de las tablas provincia, localidad y entidad tal como quedan en la BD.

Deja en la carpeta informe_carga/:
  - Informe_CV.txt, Informe_CAN.txt, Informe_CAT.txt  (informe de carga de cada fuente)
  - Datos_CV.txt,   Datos_CAN.txt,   Datos_CAT.txt    (volcado de las tablas tras cada carga)
  - resultados.json                                   (todo lo anterior, para montar el PDF)

Al terminar, la BD se queda solo con la última fuente cargada. Para la demo se puede vaciar y
cargar las tres juntas desde carga.html.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from ongfinder.bots.bot_general import cerrar_bot                      # noqa: E402
from ongfinder.carga.servicio import NOMBRE_COMUNIDAD, ErrorFuente, procesar_fuente  # noqa: E402
from ongfinder.db.connection import get_conn                           # noqa: E402
from ongfinder.db.repository import count, vaciar_almacen              # noqa: E402
from ongfinder.entrega import SUFIJO, TABLAS, _tabla_texto             # noqa: E402

CARPETA = ROOT / "informe_carga"
FUENTES = ["cv", "canarias", "cat"]


def volcado_tablas() -> dict[str, list[dict]]:
    """Contenido de las tres tablas de la BD, tal como están ahora."""
    with get_conn() as conn:
        return {tabla: [dict(f) for f in conn.execute(consulta).fetchall()]
                for tabla, consulta in TABLAS.items()}


def texto_informe(inf: dict) -> list[str]:
    """Informe de una fuente en texto: i) correctos, ii) reparados, iii) rechazados."""
    correctos = [r for r in inf["registros"] if r["estado"] == "anadido" and not r["reparaciones"]]
    reparados = [r for r in inf["registros"] if r["estado"] == "anadido" and r["reparaciones"]]
    rechazados = [r for r in inf["registros"] if r["estado"] == "rechazado"]
    lineas = [
        f"INFORME DE CARGA - {inf['comunidad']} ({SUFIJO[inf['fuente']]})",
        f"Fecha: {inf['fecha']}",
        f"Registros leídos de la fuente: {inf['leidos']}",
        f"Entidades en la BD tras la carga (empezando con la BD vacía): {inf['en_bd']}",
        "",
        f"i) REGISTROS CORRECTOS INSERTADOS SIN CAMBIOS: {len(correctos)}",
    ]
    lineas += [f"  {n}. {r['nombre']}" for n, r in enumerate(correctos, 1)]
    lineas += ["", f"ii) REGISTROS REPARADOS E INSERTADOS: {len(reparados)}"]
    for n, r in enumerate(reparados, 1):
        lineas.append(f"  {n}. {r['nombre']}")
        lineas += [f"       - {rep}" for rep in r["reparaciones"]]
    lineas += ["", f"iii) REGISTROS RECHAZADOS: {len(rechazados)}"]
    for n, r in enumerate(rechazados, 1):
        lineas += [f"  {n}. {r['nombre']}", f"       Motivo: {r['motivo']}"]
    lineas += ["", f"Comprobación: {len(correctos)} correctos + {len(reparados)} reparados + "
                   f"{len(rechazados)} rechazados = {len(correctos) + len(reparados) + len(rechazados)} "
                   f"(leídos: {inf['leidos']})"]
    return lineas


def texto_datos(inf: dict) -> list[str]:
    lineas = [f"DATOS DE LA BD TRAS CARGAR {inf['comunidad']} ({SUFIJO[inf['fuente']]})",
              f"Fecha: {inf['fecha']}"]
    for tabla, filas in inf["tablas"].items():
        lineas += ["", f"TABLA {tabla.upper()} ({len(filas)} filas)"] + _tabla_texto(filas)
    return lineas


def main(fuentes: list[str]) -> None:
    CARPETA.mkdir(exist_ok=True)
    ruta_json = CARPETA / "resultados.json"
    resultados = json.loads(ruta_json.read_text(encoding="utf-8")) if ruta_json.exists() else {}
    try:
        for nombre in fuentes:
            print(f"\n=== {NOMBRE_COMUNIDAD[nombre]}: vaciando la BD y cargando... ===")
            vaciar_almacen()
            try:
                inf = procesar_fuente(nombre)
            except ErrorFuente as e:
                sys.exit(f"{e}\n¿Está arrancado 'python main.py' en otra terminal?")
            inf["fecha"] = f"{datetime.now():%d/%m/%Y %H:%M}"
            inf["en_bd"] = count()
            inf["tablas"] = volcado_tablas()
            resultados[nombre] = inf
            sufijo = SUFIJO[nombre]
            (CARPETA / f"Informe_{sufijo}.txt").write_text("\n".join(texto_informe(inf)) + "\n", encoding="utf-8")
            (CARPETA / f"Datos_{sufijo}.txt").write_text("\n".join(texto_datos(inf)) + "\n", encoding="utf-8")
            print(f"Leídos {inf['leidos']} | en la BD {inf['en_bd']} | reparados {inf['reparados']} | "
                  f"rechazados {inf['descartados']}  -> informe_carga/Informe_{sufijo}.txt")
            ruta_json.write_text(json.dumps(resultados, ensure_ascii=False, indent=2, default=str),
                                 encoding="utf-8")
    finally:
        cerrar_bot()
    print(f"\nListo. Resultados en {CARPETA}")


if __name__ == "__main__":
    pedidas = sys.argv[1:] or FUENTES
    desconocidas = [f for f in pedidas if f not in FUENTES]
    if desconocidas:
        sys.exit(f"Fuente desconocida: {', '.join(desconocidas)}. Usa: {', '.join(FUENTES)}")
    main(pedidas)
