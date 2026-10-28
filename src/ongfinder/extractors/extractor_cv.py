"""Extractor Comunitat Valenciana (fuente CSV)."""
from ongfinder.extractors.comun import DATA

ORIGEN = DATA / "entidades_CV.csv"


def leer_fuente() -> list[dict]:
    """PASO 1 (wrapper): lee el CSV y lo devuelve como lista de diccionarios."""
    # TODO
    return []


def mapear(registro: dict) -> dict | None:
    """PASO 2: convierte un registro del CSV al esquema global. Devuelve None si no vale."""
    # TODO
    return None
