"""Wrapper Canarias (fuente JSON).

API REST que lee el JSON original y lo devuelve tal cual, registro a registro y SIN transformar:
no conoce el esquema global ni corrige nada (eso es trabajo del extractor de Canarias).

Arrancar (desde la raíz del proyecto):
    uvicorn ongfinder.wrappers.wrapper_can:app --port 8003 --app-dir src
Documentación: http://localhost:8003/docs
"""
import json

from fastapi import FastAPI, HTTPException

from ongfinder.extractors.comun import DATA

app = FastAPI(
    title="Wrapper Canarias",
    description="Devuelve el JSON de entidades de Canarias sin transformar: un objeto del fichero "
                "= un objeto de la respuesta, con las mismas claves y valores (incluido el '_U' "
                "que la fuente usa como valor vacío).",
    version="1.0.0",
)

# Ruta del dataset original (JSON) que sirve este wrapper
ORIGEN = DATA / "datos-abiertos-csv-segundo-trimestre26.json"

# Ejemplo que aparece en Swagger (/docs): un registro real del JSON
EJEMPLO = [{
    "nif": "G38701553", "denominacion": "Asociacion Padisbalta", "numero_registro": "ERE2006CA00009",
    "direccion_tipo_via": "Calle", "direccion_nombre_via": "Behahore", "direccion_numero": "4",
    "direccion_complemento": "_U", "direccion_provincia_id": "38",
    "direccion_provincia_nombre": "Santa Cruz de Tenerife", "direccion_municipio_id": "38080",
    "direccion_municipio_nombre": "Breña Alta", "direccion_isla_id": "LP",
    "direccion_isla_nombre": "La Palma", "telefono_1": "(34)922433500", "telefono_2": "_U",
    "pagina_web": "_U", "area_id": "09", "area_nombre": "Voluntariado",
    "subarea_id": "_U", "subarea_nombre": "_U",
}]


@app.get(
    "/entidades",
    summary="Todas las entidades de la fuente CAN",
    response_description="Lista con un objeto por registro del JSON (claves y valores tal cual).",
    responses={
        200: {"content": {"application/json": {"example": EJEMPLO}}},
        503: {"description": "No se puede leer el fichero JSON de origen",
              "content": {"application/json": {"example": {
                  "detail": f"No se encuentra el fichero de origen {ORIGEN.name}"}}}},
    },
)
def entidades() -> list[dict]:
    """Lee el JSON de Canarias y devuelve todos sus registros sin cambiar nada."""
    try:
        with open(ORIGEN, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise HTTPException(status_code=503,
                            detail=f"No se encuentra el fichero de origen {ORIGEN.name}")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise HTTPException(status_code=503,
                            detail=f"No se puede leer el fichero de origen {ORIGEN.name}: {e}")
