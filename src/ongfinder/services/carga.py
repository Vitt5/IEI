"""Orquesta la carga: extractor -> informe ETL -> almacén de datos."""
from ongfinder.api.schemas import InformeCarga


def cargar_fuentes(fuentes: list[str]) -> InformeCarga:
    """Para cada fuente: ejecutar su extractor, cargar `records` con repository.upsert_records
    y devolver el informe (Extraction.informe()). Las rutas de los ficheros de origen
    saldrán de la configuración (config.py)."""
    raise NotImplementedError("Pendiente")
