from typing import Literal
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from ongfinder.carga.servicio import cargar_fuentes
from ongfinder.db.repository import vaciar_almacen
from ongfinder.db.connection import init_db

app = FastAPI(title="API de carga", description="Carga el almacén de datos desde los wrappers.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

class PeticionCarga(BaseModel):
    fuentes: list[Literal["cv", "cat", "canarias"]] = Field(min_length=1)

@app.on_event("startup")
def arrancar():
    init_db()

@app.post("/api/carga", summary="Carga una o varias fuentes en el almacén")
def cargar(peticion: PeticionCarga) -> dict:
    return cargar_fuentes(peticion.fuentes)

@app.delete("/api/almacen", summary="Borra todo el almacén de datos")
def borrar() -> dict:
    return {"borradas": vaciar_almacen()}