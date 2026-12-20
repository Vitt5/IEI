"""API de búsqueda: consulta el almacén de datos unificado (Neon).

Solo LEE la BD: nunca llama a wrappers ni extractores. La usan el formulario de búsqueda
y el mapa (mashup) del front-end.

Arranque (desde la raíz del repo):
    uvicorn ongfinder.apis.api_busqueda:app --app-dir src --reload --port 8000

Documentación interactiva (Swagger): http://localhost:8000/docs
"""
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from ongfinder.db import repository
from ongfinder.db.connection import init_db
from ongfinder.models import AMBITOS, Entidad

# Tipo con los valores válidos del enum de la BD: Pydantic devuelve 422 si llega otro
Ambito = Literal[tuple(AMBITOS)]


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    init_db()   # crea las tablas si no existen (idempotente): así no falla con la BD recién creada
    yield


app = FastAPI(
    title="API de búsqueda",
    description="Consulta el almacén de datos unificado de ONGD (Comunitat Valenciana, "
                "Catalunya y Canarias). Solo lectura: no conoce las fuentes ni los wrappers.",
    version="1.0.0",
    lifespan=ciclo_de_vida,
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
    """Una entidad (ONGD) tal como la devuelve la API."""
    id: int = Field(description="Identificador de la entidad en el almacén (cod_entidad)")
    nombre: str
    ambito: str = Field(description="Código del enum de ámbitos, p. ej. 'MAYORES' (el que se usa para filtrar)")
    ambito_texto: str = Field(description="Texto legible del ámbito, para mostrar al usuario")
    direccion: str | None
    codigo_postal: str | None
    localidad: str = Field(description="Nombre de la localidad")
    provincia: str = Field(description="Nombre de la provincia")
    latitud: float | None = Field(description="Puede ser null si la entidad no se pudo geolocalizar")
    longitud: float | None = Field(description="Puede ser null si la entidad no se pudo geolocalizar")
    descripcion: str | None
    contacto: str | None = Field(description="Datos de contacto en texto libre, tal como vienen de la fuente")
    url: str | None


class AmbitoOut(BaseModel):
    """Una opción del desplegable de ámbitos del formulario."""
    valor: str = Field(description="Valor que hay que mandar en el filtro 'ambito'")
    texto: str = Field(description="Texto para mostrar en el desplegable")


# ---------- Conversión Entidad (objeto de la BD) -> JSON ----------

def entidad_a_json(e: Entidad) -> dict:
    """Convierte una Entidad de la BD al formato de EntidadOut.

    Aplana la localidad y la provincia a sus nombres y añade el texto legible del ámbito.
    """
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

    - `localidad` y `provincia`: coincidencia parcial, sin distinguir mayúsculas ni tildes
      (`'valencia'` encuentra `'València'`).
    - `codigo_postal`: coincidencia por prefijo (`'46'` encuentra `'46001'`).
    - `ambito`: coincidencia exacta con un valor de `GET /api/ambitos`.
    - Si no se envía ningún filtro, devuelve todas las entidades.

    Los resultados van ordenados por nombre y se cortan a 10.000 como máximo.
    """
    entidades = repository.buscar(
        localidad=filtro.localidad,
        codigo_postal=filtro.codigo_postal,
        provincia=filtro.provincia,
        ambito=filtro.ambito,
        limit=10000,
    )

    resultado = []
    for entidad in entidades:
        resultado.append(entidad_a_json(entidad))
    return resultado


@app.get("/api/entidades", summary="Todas las entidades (para el mapa)", response_model=list[EntidadOut])
def todas():
    """Todas las entidades del almacén, ordenadas por nombre.

    Incluye entidades sin coordenadas (`latitud`/`longitud` a null): el mapa debe descartarlas.
    """
    entidades = repository.search()  # sin filtros = todas

    resultado = []
    for entidad in entidades:
        resultado.append(entidad_a_json(entidad))
    return resultado


@app.get("/api/entidades/zona", summary="Entidades de la zona visible del mapa",
         response_model=list[EntidadOut],
         responses={422: {"description": "Coordenadas fuera de rango o rectángulo mal formado"}})
def en_zona(
    min_lat: float = Query(ge=-90, le=90, description="Latitud del borde sur", examples=[38.0]),
    min_lon: float = Query(ge=-180, le=180, description="Longitud del borde oeste", examples=[-1.5]),
    max_lat: float = Query(ge=-90, le=90, description="Latitud del borde norte", examples=[40.8]),
    max_lon: float = Query(ge=-180, le=180, description="Longitud del borde este", examples=[0.6]),
    ambito: Ambito | None = Query(None, description="Opcional: solo las de este ámbito"),
):
    """Entidades cuyas coordenadas caen dentro del rectángulo que se ve en el mapa.

    El mapa la llama cada vez que el usuario lo mueve o hace zoom, con los bordes de la vista.
    Las entidades sin coordenadas no aparecen.
    """
    if min_lat > max_lat or min_lon > max_lon:
        raise HTTPException(status_code=422, detail="min_lat/min_lon deben ser menores que max_lat/max_lon")
    entidades = repository.buscar_en_zona(min_lat, min_lon, max_lat, max_lon, ambito)
    return [entidad_a_json(e) for e in entidades]


@app.get("/api/ambitos", summary="Ámbitos disponibles", response_model=list[AmbitoOut])
def ambitos():
    """Ámbitos con al menos una entidad (en el orden del enum), para el desplegable del formulario."""
    resultado = []
    for codigo in repository.list_ambitos():
        texto = AMBITOS.get(codigo, codigo)  # si no hay traducción, se usa el propio código
        resultado.append({"valor": codigo, "texto": texto})
    return resultado