from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from ongfinder.db import repository
from ongfinder.models import AMBITOS

app = FastAPI(title="API de búsqueda", description="Consulta el almacén de datos unificado.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

class FiltroBusqueda(BaseModel):
    localidad: str | None = None
    codigo_postal: str | None = None
    provincia: str | None = None
    ambito: str | None = None

@app.post("/api/busqueda", summary="Búsqueda por formulario")
def buscar(f: FiltroBusqueda) -> list[dict]:
    return [entidad_a_json(e) for e in repository.buscar(**f.model_dump())]

@app.get("/api/entidades", summary="Todas las entidades (para el mapa)")
def todas() -> list[dict]:
    return [entidad_a_json(e) for e in repository.search()]

@app.get("/api/ambitos", summary="Ámbitos disponibles")
def ambitos() -> list[dict]:
    return [{"valor": a, "texto": AMBITOS[a]} for a in repository.list_ambitos()]