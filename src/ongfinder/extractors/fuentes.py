"""Fuentes que se pueden cargar: nombre visible -> (clave del extractor, fichero de origen).

Catalunya no tiene todavía extractor (clave None): la UI la muestra deshabilitada.
"""
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[3] / "data"

FUENTES: dict[str, tuple[str | None, Path]] = {
    "Catalunya": (None, DATA_DIR / "Entitats_ONGD_pretty.xml"),
    "Comunitat Valenciana": ("cv", DATA_DIR / "entidades_CV.csv"),
    "Canarias": ("canarias", DATA_DIR / "datos-abiertos-csv-segundo-trimestre26.json"),
}
