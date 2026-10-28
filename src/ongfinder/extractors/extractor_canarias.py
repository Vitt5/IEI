"""Extractor Canarias (fuente JSON)."""
from ongfinder.extractors.comun import DATA

ORIGEN = DATA / "datos-abiertos-csv-segundo-trimestre26.json"


def leer_fuente() -> list[dict]:
    """PASO 1 (wrapper): lee el JSON y lo devuelve como lista de diccionarios."""
    # TODO
    return []


def mapear(registro: dict) -> dict | None:
    """PASO 2: convierte un registro del JSON al esquema global. Devuelve None si no vale."""
    # TODO
    return None
