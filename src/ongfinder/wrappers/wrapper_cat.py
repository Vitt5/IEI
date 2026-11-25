from fastapi import FastAPI
from ongfinder.extractors.comun import DATA

app = FastAPI(title="Wrapper Comunitat Valenciana",
              description="Devuelve el xml de entidades de la CAT en formato JSON, sin transformar.")
ORIGEN = DATA / "Entitats_ONGD_pretty.xml"

@app.get("/entidades", summary="Todas las entidades de la fuente CAT")
def entidades() -> list[dict]:
    #Añadir metodo
    return None
