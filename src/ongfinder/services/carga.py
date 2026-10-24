"""Orquesta la carga: extractor -> informe ETL -> almacén de datos."""
import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path

from ongfinder.db import repository
from ongfinder.extractors import EXTRACTORS, load_records
from ongfinder.extractors.fuentes import FUENTES
from ongfinder.loaders.base import load_file


def cargar_fuente(nombre: str, ruta_override: Path | None = None) -> dict:
    """Ejecuta el extractor de una fuente (por su nombre visible), carga los registros válidos
    y devuelve el informe ETL (Extraction.informe())."""
    clave, ruta_defecto = FUENTES[nombre]
    ruta = ruta_override or ruta_defecto
    if clave is None:
        return cargar_fichero(ruta)
    res = EXTRACTORS[clave](ruta)
    repository.upsert_records(res.records)
    return res.informe()


def cargar_fichero(ruta: str | Path) -> dict:
    """Carga un fichero suelto: el de una fuente conocida (se extrae), un JSON ya extraído
    (esquema global) o cualquier otro CSV/JSON/XML (loaders genéricos). Devuelve un informe
    con el mismo formato."""
    ruta = Path(ruta)
    for nombre, (clave, origen) in FUENTES.items():
        if clave is not None and (origen.name == ruta.name or (origen.exists() and ruta.exists() and origen.resolve() == ruta.resolve())):
            return cargar_fuente(nombre, ruta_override=ruta)
    if ruta.suffix.lower() == ".json":
        registros = load_records(ruta)
        if isinstance(registros, list) and all(isinstance(r, dict) and {"nombre", "ambito", "localidad",
                                                                       "provincia"} <= r.keys() for r in registros):
            repository.upsert_records(registros)
            return {"fuente": ruta.name, "total": len(registros), "cargados": len(registros),
                    "reparados": 0, "rechazados": 0}
    entidades = load_file(ruta)
    if not entidades:
        raise ValueError(f"{ruta.name}: no hay ninguna ONG válida (con nombre, ámbito, localidad y provincia)")
    repository.upsert_many(entidades)
    total = _contar_registros(ruta)
    return {"fuente": ruta.name, "total": total, "cargados": len(entidades), "reparados": 0,
            "rechazados": total - len(entidades)}


def _contar_registros(ruta: Path) -> int:
    """Nº de registros del fichero, cargables o no (para el informe)."""
    suf = ruta.suffix.lower()
    if suf == ".csv":
        with open(ruta, newline="", encoding="utf-8-sig") as f:
            return sum(1 for _ in csv.DictReader(f))
    if suf == ".json":
        data = json.loads(ruta.read_text(encoding="utf-8"))
        return len(next(iter(data.values())) if isinstance(data, dict) else data)
    return len(ET.parse(ruta).getroot())
