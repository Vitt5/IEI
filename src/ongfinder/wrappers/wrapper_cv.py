import csv
from fastapi import FastAPI
from ongfinder.extractors.comun import DATA

app = FastAPI(title="Wrapper Comunitat Valenciana",
              description="Devuelve el CSV de entidades de la CV en formato JSON, sin transformar.")
ORIGEN = DATA / "entidades_CV.csv"

@app.get("/entidades", summary="Todas las entidades de la fuente CV")
def entidades() -> list[dict]:
    #Añadir metodo
    return None
