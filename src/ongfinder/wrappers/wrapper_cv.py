"""Wrapper Comunitat Valenciana (fuente CSV).

API REST que lee el CSV original y lo devuelve en JSON, fila a fila y SIN transformar:
no conoce el esquema global ni corrige nada (eso es trabajo del extractor CV).

Arrancar (desde la raíz del proyecto):
    uvicorn ongfinder.wrappers.wrapper_cv:app --port 8001 --app-dir src
Documentación: http://localhost:8001/docs
"""
import csv

from fastapi import FastAPI, HTTPException

from ongfinder.extractors.comun import DATA

app = FastAPI(
    title="Wrapper Comunitat Valenciana",
    description="Devuelve el CSV de entidades de la Comunitat Valenciana en formato JSON, "
                "sin transformar: una fila del CSV = un objeto JSON con las mismas columnas "
                "y los valores como texto, tal cual vienen en el fichero.",
    version="1.0.0",
)

##ruta del dataset original (CSV) que sirve este wrapper
ORIGEN = DATA / "entidades_CV.csv"

# Ejemplo que aparece en Swagger (/docs): primera fila real del CSV, recortada
EJEMPLO = [{
    "WKT": "POINT (724558 4371330)", "id": "1491", "ni_centro": "11119",
    "tipo_centro": "VIVIENDAS TUTELADAS",
    "nombre": "Accem - V.T. colect. desfavorecidos Cuenca", "max": "4", "entidad": "ACCEM",
    "domici": "C/ Cuenca, nº 89, planta 1ª pta. 2", "leyenda": "Entidad Privada",
    "cod_ine_mun": "46250", "provincia": "València/Valencia", "comarca": "València",
    "municipio": "València",
    "sector": "POBLACIÓN EN GENERAL Y COLECTIVOS SOCIALMENTE DESFAVORECIDOS",
    "clasificacion": "POBLACIÓN EN GENERAL Y COLECTIVOS SOCIALMENTE DESFAVORECIDOS",
    "pobtotal": "790201", "email": "agomezc@accem.es", "telefono": "963496977",
    "f_resolu": "2022-07-15 00:00:00", "x_25830": "724558", "y_25830": "4371330",
}]


@app.get(
    "/entidades",
    summary="Todas las entidades de la fuente CV",
    response_description="Lista con una entrada por fila del CSV (columnas y valores tal cual).",
    responses={
        200: {"content": {"application/json": {"example": EJEMPLO}}},
        503: {"description": "No se puede leer el fichero CSV de origen",
              "content": {"application/json": {"example": {
                  "detail": "No se encuentra el fichero de origen entidades_CV.csv"}}}},
    },
)
def entidades() -> list[dict[str, str | None]]:
    """Lee `entidades_CV.csv` y devuelve todas sus filas en JSON.

    - Las claves son los nombres de las columnas de la cabecera del CSV.
    - Los valores se devuelven como texto, sin limpiar ni convertir
      (p. ej. `"y_25830": "4333847,00"` sale tal cual).
    """
    try:
        # utf-8-sig: igual que utf-8, pero si el fichero trae BOM lo quita
        # (si no, la primera columna se llamaría "﻿WKT" en vez de "WKT")
        with open(ORIGEN, encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        raise HTTPException(status_code=503,
                            detail=f"No se encuentra el fichero de origen {ORIGEN.name}")
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        raise HTTPException(status_code=503,
                            detail=f"No se puede leer el fichero de origen {ORIGEN.name}: {e}")
