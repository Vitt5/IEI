"""API de búsqueda: consulta el almacén de datos unificado (Neon).

Solo LEE la BD: nunca llama a wrappers ni extractores. La usan el formulario de búsqueda
y el mapa (mashup) del front-end.

Documentación: http://localhost:8000/docs
"""
from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from ongfinder.db import repository
from ongfinder.models import AMBITOS, Entidad

# Tipo con los valores válidos del enum de la BD: Pydantic devuelve 422 si llega otro
Ambito = Literal[tuple(AMBITOS)]

app = FastAPI(
    title="API de búsqueda",
    description="Consulta el almacén de datos unificado de ONGD (Comunitat Valenciana, "
                "Catalunya y Canarias). Solo lectura: no conoce las fuentes ni los wrappers.",
)
# El front-end se sirve desde otro puerto/origen, así que hace falta CORS
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

class FiltroBusqueda(BaseModel):
    """Filtros del formulario. Todos opcionales; los que lleguen se combinan con AND."""
    localidad: str | None = Field(None, description="Parte del nombre de la localidad (sin distinguir mayúsculas)")
    codigo_postal: str | None = Field(None, description="Código postal o su comienzo (p. ej. '46' o '46001')")
    provincia: str | None = Field(None, description="Parte del nombre de la provincia")
    ambito: Ambito | None = Field(None, description="Valor del enum de ámbitos (ver GET /api/ambitos)")

    model_config = ConfigDict(json_schema_extra={"examples": [
        {"localidad": None, "codigo_postal": None, "provincia": "Valencia", "ambito": "MAYORES"}]})


class EntidadOut(BaseModel):
    id: int
    nombre: str
    ambito: str
    ambito_texto: str
    direccion: str | None
    codigo_postal: str | None
    localidad: str
    provincia: str
    latitud: float | None
    longitud: float | None
    descripcion: str | None
    contacto: str | None
    url: str | None


class AmbitoOut(BaseModel):
    valor: str = Field(description="Valor que hay que mandar en el filtro 'ambito'")
    texto: str = Field(description="Texto para mostrar en el desplegable")


# ---------- Conversión Entidad (objeto de la BD) -> JSON ----------

def entidad_a_json(e: Entidad) -> dict:
    return {
        "id": e.cod_entidad,
        "nombre": e.nombre,
        "ambito": e.ambito,
        "ambito_texto": AMBITOS.get(e.ambito, e.ambito),
        "direccion": e.direccion,
        "codigo_postal": e.codigo_postal,
        "localidad": e.localidad.nombre,
        "provincia": e.localidad.provincia.nombre,
        "latitud": e.latitud,
        "longitud": e.longitud,
        "descripcion": e.descripcion,
        "contacto": e.contacto,
        "url": e.url,
    }


# ---------- Endpoints ----------

@app.post("/api/busqueda", summary="Búsqueda por formulario", response_model=list[EntidadOut])
def buscar(filtro: FiltroBusqueda):
    """Devuelve las entidades que cumplen **todos** los filtros enviados.
    """
    entidades = repository.buscar(**filtro.model_dump(), limit=10_000)
    return [entidad_a_json(e) for e in entidades]


@app.get("/api/entidades", summary="Todas las entidades (para el mapa)", response_model=list[EntidadOut])
def todas():
    """Todas las entidades del almacén."""
    return [entidad_a_json(e) for e in repository.search()]


@app.get("/api/ambitos", summary="Ámbitos disponibles", response_model=list[AmbitoOut])
def ambitos():
    return [{"valor": a, "texto": AMBITOS.get(a, a)} for a in repository.list_ambitos()]