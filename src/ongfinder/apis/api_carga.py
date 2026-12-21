"""API de carga: llena (o vacía) el almacén de datos a partir de las fuentes.

Es la única parte del back-end que habla con los wrappers: por cada fuente pide los datos a su
wrapper, los pasa por el extractor (mapping), la IA y el bot, y los guarda en la BD (Neon).
La usa el formulario de carga del front-end (carga.html).

Arrancar (desde la raíz del proyecto):
    uvicorn ongfinder.apis.api_carga:app --port 8010 --app-dir src
Documentación: http://localhost:8010/docs
"""
import threading
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from ongfinder.carga.servicio import cargar_fuentes, entidades_por_fuente
from ongfinder.db.connection import init_db
from ongfinder.db.repository import count, vaciar_almacen

Fuente = Literal["cv", "cat", "canarias"]


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    init_db()   # crea las tablas si no existen (idempotente)
    yield


app = FastAPI(
    title="API de carga",
    description="Carga el almacén de datos unificado de ONGD a partir de las fuentes "
                "(Comunitat Valenciana, Catalunya y Canarias), pidiendo los datos a sus wrappers. "
                "También permite vaciar el almacén.",
    version="1.0.0",
    lifespan=ciclo_de_vida,
)
# El front-end se sirve desde otro puerto/origen, así que hace falta CORS
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# Solo una carga a la vez: el bot usa un único navegador y dos cargas a la vez se pisarían
_cargando = threading.Lock()


# ---------- Modelos (salen como esquemas en /docs) ----------

class PeticionCarga(BaseModel):
    """Fuentes marcadas en el formulario. "Seleccionar todas" = mandar las tres."""
    fuentes: list[Fuente] = Field(min_length=1, description="Fuentes a cargar: cv, cat y/o canarias")

    model_config = ConfigDict(json_schema_extra={"examples": [{"fuentes": ["cv", "cat", "canarias"]}]})


class RegistroInforme(BaseModel):
    estado: Literal["anadido", "rechazado"]
    nombre: str
    reparaciones: list[str] | None = Field(None, description="Solo en los añadidos: qué se ha corregido")
    motivo: str | None = Field(None, description="Solo en los rechazados: por qué no ha entrado")


class InformeFuente(BaseModel):
    fuente: Fuente
    comunidad: str
    leidos: int = Field(description="Registros que ha devuelto el wrapper")
    mapeados: int = Field(description="Registros que han pasado el mapping al esquema global")
    procesados: int
    cargados: int = Field(description="Entidades insertadas/actualizadas en la BD")
    reparados: int = Field(description="Añadidos a los que se ha corregido algún dato")
    descartados: int
    registros: list[RegistroInforme] = Field(description="Resultado de cada registro, en el orden de la fuente")
    error: str | None = Field(None, description="Si no se ha podido cargar la fuente (p. ej. wrapper caído)")


class InformeCarga(BaseModel):
    fuentes: list[InformeFuente]
    total_en_bd: int = Field(description="Entidades que hay en el almacén al terminar")

    model_config = ConfigDict(json_schema_extra={"examples": [{
        "fuentes": [{
            "fuente": "cv", "comunidad": "Comunitat Valenciana", "leidos": 3, "mapeados": 2,
            "procesados": 2, "cargados": 1, "reparados": 1, "descartados": 2,
            "registros": [
                {"estado": "anadido", "nombre": "ASOCIACIÓN X",
                 "reparaciones": ["sin código postal -> 46001 obtenido por scraping a partir de las coordenadas"]},
                {"estado": "rechazado", "nombre": "ENTIDAD Y",
                 "motivo": "registro duplicado idéntico (todos sus datos son iguales a uno anterior)"},
            ],
            "error": None,
        }],
        "total_en_bd": 1,
    }]})


class EstadoAlmacen(BaseModel):
    total: int = Field(description="Nº de entidades en el almacén")
    fuentes: dict[Fuente, int] = Field(description="Nº de entidades de cada fuente (0 = no está cargada)")

    model_config = ConfigDict(json_schema_extra={"examples": [
        {"total": 18, "fuentes": {"cv": 9, "cat": 0, "canarias": 9}}]})


class Borrado(BaseModel):
    borradas: int = Field(description="Nº de entidades que había y se han borrado")


# ---------- Endpoints ----------

@app.post("/api/carga", summary="Carga una o varias fuentes en el almacén",
          response_model=InformeCarga, response_model_exclude_none=True,
          responses={409: {"description": "Ya hay una carga en curso"}})
def cargar(peticion: PeticionCarga):
    """Para cada fuente: pide los datos a su wrapper, los mapea al esquema global, completa
    ámbito (IA), coordenadas y CP (bot), descarta los inválidos y guarda el resto en la BD.

    **Cada fuente sustituye sus datos anteriores**: antes de guardarla se borran las entidades que
    ya hubiera de esa fuente (sus provincias); las demás fuentes no se tocan. Recargar un dataset
    no duplica entidades.
    Puede tardar varios minutos (el bot hace scraping con el navegador).
    """
    if not _cargando.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Ya hay una carga en curso; espera a que termine")
    try:
        return cargar_fuentes(peticion.fuentes)
    finally:
        _cargando.release()


@app.get("/api/almacen", summary="Cuántas entidades hay en el almacén y de qué fuentes",
         response_model=EstadoAlmacen)
def estado():
    """Total de entidades y cuántas hay de cada fuente (el formulario de carga marca las cargadas)."""
    return {"total": count(), "fuentes": entidades_por_fuente()}


@app.delete("/api/almacen", summary="Borra todo el almacén de datos", response_model=Borrado,
            responses={409: {"description": "Hay una carga en curso"}})
def borrar():
    """Vacía las tablas entidad, localidad y provincia (botón "Borrar almacén de datos")."""
    if not _cargando.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Hay una carga en curso; no se puede borrar ahora")
    try:
        return {"borradas": vaciar_almacen()}
    finally:
        _cargando.release()
