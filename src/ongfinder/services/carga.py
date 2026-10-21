"""Orquesta la carga: extractor -> informe ETL -> almacén de datos."""
from pathlib import Path

from ongfinder.db import repository
from ongfinder.extractors import EXTRACTORS, load_records
from ongfinder.extractors.fuentes import FUENTES


def cargar_fuente(nombre: str) -> dict:
    """Ejecuta el extractor de una fuente (por su nombre visible), carga los registros válidos
    y devuelve el informe ETL (Extraction.informe())."""
    clave, ruta = FUENTES[nombre]
    if clave is None:
        raise ValueError(f"{nombre}: aún no hay extractor")
    res = EXTRACTORS[clave](ruta)
    repository.upsert_records(res.records)
    return res.informe()


def cargar_fichero(ruta: str | Path) -> dict:
    """Carga un fichero suelto: el de una fuente conocida (se extrae) o un JSON ya extraído
    (esquema global). Devuelve un informe con el mismo formato."""
    ruta = Path(ruta)
    for nombre, (_, origen) in FUENTES.items():
        if origen.name == ruta.name:
            return cargar_fuente(nombre)
    if ruta.suffix.lower() == ".json":
        registros = load_records(ruta)
        if isinstance(registros, list) and all(isinstance(r, dict) and {"nombre", "ambito", "localidad",
                                                                       "provincia"} <= r.keys() for r in registros):
            repository.upsert_records(registros)
            return {"fuente": ruta.name, "total": len(registros), "cargados": len(registros),
                    "reparados": 0, "rechazados": 0}
    raise ValueError(f"Fichero no reconocido: {ruta.name}")
