"""API de búsqueda (formulario de acceso + mapa)."""
from fastapi import APIRouter, HTTPException, Query

from ongfinder.api.schemas import Ambito, EntidadOut

router = APIRouter(prefix="/api", tags=["búsqueda"])

PENDIENTE = HTTPException(status_code=501, detail="Pendiente de implementar")


@router.get("/ambitos", response_model=list[Ambito], summary="Ámbitos disponibles")
def listar_ambitos():
    # TODO: repository.list_ambitos()
    raise PENDIENTE


@router.get("/entidades", response_model=list[EntidadOut], summary="Búsqueda por formulario")
def buscar_entidades(
    localidad: str | None = Query(None, description="Nombre (o parte) de la localidad"),
    codigo_postal: str | None = Query(None, pattern=r"^\d{5}$"),
    provincia: str | None = Query(None),
    ambito: Ambito | None = Query(None, description="Tipo de entidad"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    # TODO: repository.buscar(...) con filtros opcionales combinados con AND
    raise PENDIENTE


@router.get("/entidades/mapa", response_model=list[EntidadOut],
            summary="Entidades dentro de la zona visible del mapa")
def entidades_en_zona(
    min_lat: float = Query(..., ge=-90, le=90), max_lat: float = Query(..., ge=-90, le=90),
    min_lon: float = Query(..., ge=-180, le=180), max_lon: float = Query(..., ge=-180, le=180),
    ambito: Ambito | None = Query(None),
):
    # TODO: repository.buscar_en_zona(min_lat, min_lon, max_lat, max_lon, ambito)
    raise PENDIENTE
