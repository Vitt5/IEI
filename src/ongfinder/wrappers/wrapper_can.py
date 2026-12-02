import json

from fastapi import FastAPI
from ongfinder.extractors.comun import DATA

app = FastAPI(
    title="Wrapper Canarias",
    description="Expone las entidades de la fuente de Canarias como JSON, sin transformar.",
)
ORIGEN = DATA / "datos-abiertos-csv-segundo-trimestre26.json"

def leer_fuente() -> list[dict]:
    """Lee el JSON y lo devuelve como lista de diccionarios."""
    with open(ORIGEN, encoding="utf-8") as f:
        return json.load(f)


@app.get("/entidades", summary="Todas las entidades de la fuente de Canarias")
def entidades() -> list[dict]:
    """Endpoint que ejecuta la lectura del wrapper y devuelve los registros."""
    return leer_fuente()
