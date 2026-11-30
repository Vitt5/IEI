"""Archivos que pide el profesor para la Entrega 1, uno por extractor (tras cargar desde una BD vacía).

  Informe_XXX.txt -> informe de carga: nº de insertados, reparados (error y acción) y rechazados (error)
  Datos_XXX.txt   -> exportación de las tablas de la BD (provincia, localidad, entidad) en forma tabular

XXX es CV, CAN o CAT. Se guardan en la carpeta entrega1/ de la raíz del proyecto.
"""
from datetime import datetime

from ongfinder.config import ROOT
from ongfinder.db.connection import get_conn

CARPETA = ROOT / "entrega1"
SUFIJO = {"cv": "CV", "canarias": "CAN", "cat": "CAT"}

# Tablas que se exportan, en orden (de la que no depende de nadie a la que depende de las demás)
TABLAS = {
    "provincia": "SELECT codigo, nombre FROM provincia ORDER BY codigo",
    "localidad": "SELECT codigo, nombre, provincia_codigo FROM localidad ORDER BY codigo",
    "entidad": """SELECT cod_entidad, nombre, ambito::text AS ambito, direccion, codigo_postal,
                         longitud, latitud, descripcion, contacto, url, localidad_codigo
                  FROM entidad ORDER BY cod_entidad""",
}


def escribir_informe(nombre: str, comunidad: str, leidos: int, seguimiento: dict[int, dict]) -> None:
    """Archivo 1: Informe_XXX.txt.

    seguimiento es el mismo diccionario que usa main.py para el informe por pantalla:
    índice original del registro -> {"estado": "anadido"|"rechazado", "nombre", "reparaciones"|"motivo"}.
    """
    en_orden = [seguimiento[i] for i in sorted(seguimiento)]   # en el orden del fichero de origen
    reparados = [s for s in en_orden if s["estado"] == "anadido" and s.get("reparaciones")]
    rechazados = [s for s in en_orden if s["estado"] == "rechazado"]
    insertados = _contar_entidades()   # lo que hay de verdad en la BD (se vació antes de cargar)

    lineas = [
        f"INFORME DE CARGA - {comunidad} ({SUFIJO[nombre]})",
        f"Fecha: {datetime.now():%d/%m/%Y %H:%M}",
        f"Registros leídos de la fuente: {leidos}",
        "",
        f"i) NÚMERO DE REGISTROS CORRECTOS INSERTADOS EN LA BD: {insertados}",
        "",
        f"ii) REGISTROS REPARADOS: {len(reparados)}",
        "    (insertados en la BD tras corregir o completar algún dato; cada línea indica el error y la acción)",
    ]
    for n, s in enumerate(reparados, 1):
        lineas.append(f"  {n}. {s['nombre']}")
        lineas += [f"       - {reparacion}" for reparacion in s["reparaciones"]]
    lineas += ["", f"iii) REGISTROS RECHAZADOS: {len(rechazados)}"]
    for n, s in enumerate(rechazados, 1):
        lineas.append(f"  {n}. {s['nombre']}")
        lineas.append(f"       Error: {s['motivo']}")

    _guardar(f"Informe_{SUFIJO[nombre]}.txt", lineas)


def exportar_datos(nombre: str, comunidad: str) -> None:
    """Archivo 2: Datos_XXX.txt, con el contenido de cada tabla de la BD en forma de tabla."""
    lineas = [f"DATOS DE LA BD UNIFICADA TRAS CARGAR {comunidad} ({SUFIJO[nombre]})",
              f"Fecha: {datetime.now():%d/%m/%Y %H:%M}"]
    with get_conn() as conn:
        for tabla, consulta in TABLAS.items():
            filas = conn.execute(consulta).fetchall()
            lineas += ["", f"TABLA {tabla.upper()} ({len(filas)} filas)"]
            lineas += _tabla_texto(filas)
    _guardar(f"Datos_{SUFIJO[nombre]}.txt", lineas)


def _contar_entidades() -> int:
    with get_conn() as conn:
        return conn.execute("SELECT count(*) AS n FROM entidad").fetchone()["n"]


def _tabla_texto(filas: list[dict]) -> list[str]:
    """Convierte las filas de una consulta en líneas de texto con columnas alineadas."""
    if not filas:
        return ["(vacía)"]
    columnas = list(filas[0])
    celdas = [["NULL" if f[c] is None else str(f[c]) for c in columnas] for f in filas]
    anchos = [max(len(c), *(len(fila[i]) for fila in celdas)) for i, c in enumerate(columnas)]

    def linea(valores):
        return " | ".join(v.ljust(a) for v, a in zip(valores, anchos))

    return [linea(columnas), "-+-".join("-" * a for a in anchos)] + [linea(fila) for fila in celdas]


def _guardar(nombre_fichero: str, lineas: list[str]) -> None:
    CARPETA.mkdir(exist_ok=True)
    ruta = CARPETA / nombre_fichero
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"Generado: {ruta.relative_to(ROOT)}")
