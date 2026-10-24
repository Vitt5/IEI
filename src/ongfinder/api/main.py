"""Back-end REST del buscador de ONGD.

Arranque (desde la raíz del proyecto):
    uvicorn ongfinder.api.main:app --app-dir src --reload
Documentación OpenAPI generada automáticamente en /docs y /openapi.json.
"""
from fastapi import FastAPI

from ongfinder.api.routers import busqueda, carga

app = FastAPI(
    title="Buscador de ONGD",
    description="API de búsqueda y API de carga del almacén de datos.",
    version="0.1.0",
)
app.include_router(busqueda.router)
app.include_router(carga.router)
