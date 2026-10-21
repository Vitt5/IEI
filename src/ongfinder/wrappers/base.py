from typing import Callable

from fastapi import FastAPI, Query


def crear_wrapper(nombre: str, leer_origen: Callable[[], list[dict]]) -> FastAPI:
    """App FastAPI con la 'API de búsqueda' de una fuente.

    `leer_origen` devuelve los registros de la fuente tal cual (sin mapping) como lista de dicts.
    """
    app = FastAPI(title=f"Wrapper {nombre}", version="0.1.0")

    @app.get("/entidades", summary=f"Registros de {nombre} en su esquema de origen")
    def entidades(limit: int = Query(1000, ge=1), offset: int = Query(0, ge=0)) -> list[dict]:
        return leer_origen()[offset:offset + limit]

    return app
