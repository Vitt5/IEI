"""API de búsqueda (formulario de acceso + mapa)."""
from fastapi import APIRouter, Query

from ongfinder.api.schemas import Ambito, EntidadOut
from ongfinder.db import repository
from ongfinder.models import AMBITOS

router = APIRouter(prefix="/api", tags=["búsqueda"])


@router.get("/ambitos", response_model=list[Ambito], summary="Ámbitos disponibles")
def listar_ambitos():
    try:
        ambitos = repository.list_ambitos()
        if ambitos:
            return [Ambito(a) for a in ambitos if a in AMBITOS]
    except Exception:
        pass
    return list(AMBITOS.keys())


@router.get("/entidades", response_model=list[EntidadOut], summary="Búsqueda por formulario")
def buscar_entidades(
    localidad: str | None = Query(None, description="Nombre (o parte) de la localidad"),
    codigo_postal: str | None = Query(None, pattern=r"^\d{5}$"),
    provincia: str | None = Query(None),
    ambito: Ambito | None = Query(None, description="Tipo de entidad"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    entidades = repository.buscar(
        localidad=localidad,
        codigo_postal=codigo_postal,
        provincia=provincia,
        ambito=ambito,
        limit=limit,
        offset=offset,
    )
    return [
        EntidadOut(
            cod_entidad=e.cod_entidad or 0,
            nombre=e.nombre,
            ambito=e.ambito,
            direccion=e.direccion,
            codigo_postal=e.codigo_postal,
            longitud=e.longitud,
            latitud=e.latitud,
            descripcion=e.descripcion,
            contacto=e.contacto,
            url=e.url,
            localidad=e.localidad.nombre,
            provincia=e.localidad.provincia.nombre,
        )
        for e in entidades
    ]


@router.get("/entidades/mapa", response_model=list[EntidadOut],
            summary="Entidades dentro de la zona visible del mapa")
def entidades_en_zona(
    min_lat: float = Query(..., ge=-90, le=90), max_lat: float = Query(..., ge=-90, le=90),
    min_lon: float = Query(..., ge=-180, le=180), max_lon: float = Query(..., ge=-180, le=180),
    ambito: Ambito | None = Query(None),
):
    entidades = repository.buscar_en_zona(min_lat, min_lon, max_lat, max_lon, ambito)
    return [
        EntidadOut(
            cod_entidad=e.cod_entidad or 0,
            nombre=e.nombre,
            ambito=e.ambito,
            direccion=e.direccion,
            codigo_postal=e.codigo_postal,
            longitud=e.longitud,
            latitud=e.latitud,
            descripcion=e.descripcion,
            contacto=e.contacto,
            url=e.url,
            localidad=e.localidad.nombre,
            provincia=e.localidad.provincia.nombre,
        )
        for e in entidades
    ]
