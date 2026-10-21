"""Fuentes de datos que se pueden cargar desde la vista de administración.

Mapea a los ficheros reales si existen en data/, o a los nombres por defecto.
"""
from pathlib import Path
from ongfinder.config import DATA_DIR


def _resolver_fuente(archivo_real: str, archivo_defecto: str) -> Path:
    p_real = DATA_DIR / archivo_real
    if p_real.exists():
        return p_real
    return DATA_DIR / archivo_defecto


FUENTES = {
    "Catalunya": _resolver_fuente("Entitats_ONGD_pretty.xml", "catalunya.xml"),
    "Comunitat Valenciana": _resolver_fuente("entidades_CV.csv", "comunitat_valenciana.csv"),
    "Canarias": _resolver_fuente("datos-abiertos-csv-segundo-trimestre26.json", "canarias.json"),
}
