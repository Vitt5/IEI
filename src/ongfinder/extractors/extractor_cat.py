"""Extractor Catalunya (fuente XML)."""
from ongfinder.extractors.comun import DATA
import xml.etree.ElementTree as ET

ORIGEN = DATA / "Entitats_ONGD_pretty.xml"


def leer_fuente() -> list[dict]:
    """PASO 1 (wrapper): lee el XML y lo devuelve como lista de diccionarios."""
    # TODO
    return []


def mapear(registro: dict) -> dict | None:
    """PASO 2: convierte un registro del XML al esquema global. Devuelve None si no vale."""
    # TODO
    return None
