"""Fuentes que se pueden cargar: nombre visible -> (clave del extractor, fichero de origen)."""
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[3] / "data"
MUESTRAS_DIR = DATA_DIR / "muestras"
EJEMPLOS_DIR = DATA_DIR / "ejemplos"

# Modos disponibles para la interfaz y el flujo de trabajo
MODO_MUESTRAS = "muestras"
MODO_COMPLETAS = "completas"
MODO_EJEMPLOS = "ejemplos"

_MODO_ACTUAL = MODO_MUESTRAS

# Por defecto el proyecto trabaja con el subconjunto de 5 registros de muestra
FUENTES: dict[str, tuple[str | None, Path]] = {
    "Catalunya": ("catalunya", MUESTRAS_DIR / "Entitats_ONGD_pretty.xml"),
    "Comunitat Valenciana": ("cv", MUESTRAS_DIR / "entidades_CV.csv"),
    "Canarias": ("canarias", MUESTRAS_DIR / "datos-abiertos-csv-segundo-trimestre26.json"),
}


def set_modo(modo: str) -> dict[str, tuple[str | None, Path]]:
    """Configura el conjunto de datos activo ('muestras', 'completas' o 'ejemplos')."""
    global _MODO_ACTUAL, FUENTES
    _MODO_ACTUAL = modo
    if modo == MODO_MUESTRAS:
        FUENTES.clear()
        FUENTES.update({
            "Catalunya": ("catalunya", MUESTRAS_DIR / "Entitats_ONGD_pretty.xml"),
            "Comunitat Valenciana": ("cv", MUESTRAS_DIR / "entidades_CV.csv"),
            "Canarias": ("canarias", MUESTRAS_DIR / "datos-abiertos-csv-segundo-trimestre26.json"),
        })
    elif modo == MODO_COMPLETAS:
        FUENTES.clear()
        FUENTES.update({
            "Catalunya": ("catalunya", DATA_DIR / "Entitats_ONGD_pretty.xml"),
            "Comunitat Valenciana": ("cv", DATA_DIR / "entidades_CV.csv"),
            "Canarias": ("canarias", DATA_DIR / "datos-abiertos-csv-segundo-trimestre26.json"),
        })
    elif modo == MODO_EJEMPLOS:
        FUENTES.clear()
        FUENTES.update({
            "Ejemplo XML": (None, EJEMPLOS_DIR / "ongs.xml"),
            "Ejemplo JSON": (None, EJEMPLOS_DIR / "ongs.json"),
            "Ejemplo CSV": (None, EJEMPLOS_DIR / "ongs.csv"),
        })
    else:
        raise ValueError(f"Modo desconocido: {modo}")
    return FUENTES


def get_modo() -> str:
    return _MODO_ACTUAL
