"""API de carga (formulario de carga del almacén de datos)."""
from fastapi import APIRouter

from ongfinder.api.schemas import BorradoOut, CargaIn, InformeCarga, InformeFuente
from ongfinder.db import repository
from ongfinder.extractors import EXTRACTORS
from ongfinder.services.carga import cargar_fuente

router = APIRouter(prefix="/api", tags=["carga"])

_NOMBRE_FUENTE = {
    "cv": "Comunitat Valenciana",
    "canarias": "Canarias",
    "catalunya": "Catalunya",
}


@router.get("/carga/fuentes", response_model=list[str], summary="Fuentes que se pueden cargar")
def listar_fuentes():
    return list(EXTRACTORS.keys())


@router.post("/carga", response_model=InformeCarga,
             summary="Carga las fuentes elegidas en el almacén y devuelve el informe ETL")
def cargar(peticion: CargaIn):
    informes = []
    for clave in peticion.fuentes:
        nombre_visible = _NOMBRE_FUENTE.get(clave, clave)
        inf = cargar_fuente(nombre_visible)
        informes.append(InformeFuente(**inf))
    return InformeCarga(fuentes=informes)


@router.delete("/almacen", response_model=BorradoOut, summary="Borra todo el almacén de datos")
def borrar_almacen():
    n = repository.vaciar_almacen()
    return BorradoOut(borradas=n)
