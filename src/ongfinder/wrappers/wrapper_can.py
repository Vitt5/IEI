from fastapi import FastAPI
from ongfinder.extractors.comun import DATA

app = FastAPI(title="Wrapper Comunitat Valenciana",
              description="Devuelve el JSON de entidades de la CAN en formato JSON, sin transformar.")
ORIGEN = DATA / "datos-abiertos-csv-segundo-trimestre26.json"

@app.get("/entidades", summary="Todas las entidades de la fuente CAN")
def entidades() -> list[dict]:
    #Añadir metodo
    return None
