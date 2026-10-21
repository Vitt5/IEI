"""API de carga (formulario de carga del almacén de datos)."""
from fastapi import APIRouter, HTTPException

from ongfinder.api.schemas import BorradoOut, CargaIn, InformeCarga

router = APIRouter(prefix="/api", tags=["carga"])

PENDIENTE = HTTPException(status_code=501, detail="Pendiente de implementar")


@router.get("/carga/fuentes", response_model=list[str], summary="Fuentes que se pueden cargar")
def listar_fuentes():
    # TODO: claves de ongfinder.extractors.EXTRACTORS
    raise PENDIENTE


@router.post("/carga", response_model=InformeCarga,
             summary="Carga las fuentes elegidas en el almacén y devuelve el informe ETL")
def cargar(peticion: CargaIn):
    # TODO: services.carga.cargar_fuente(nombre) por cada fuente de la petición
    raise PENDIENTE


@router.delete("/almacen", response_model=BorradoOut, summary="Borra todo el almacén de datos")
def borrar_almacen():
    # TODO: repository.vaciar_almacen()
    raise PENDIENTE
