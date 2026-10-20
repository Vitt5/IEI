"""Fuentes de datos que se pueden cargar desde la vista de administración.

Cambiad aquí el fichero de cada fuente cuando tengáis los datasets reales.
"""
from ongfinder.config import DATA_DIR

FUENTES = {
    "Catalunya": DATA_DIR / "catalunya.xml",
    "Comunitat Valenciana": DATA_DIR / "comunitat_valenciana.csv",
    "Canarias": DATA_DIR / "canarias.json",
}
