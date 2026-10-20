from pathlib import Path

from ongfinder.models import Ong

# Alias de columnas/campos de las distintas fuentes -> campo normalizado
ALIASES = {
    "name": "nombre", "nombre": "nombre",
    "ambito": "ambito", "tipo": "ambito", "sector": "ambito", "category": "ambito",
    "descripcion": "descripcion", "description": "descripcion",
    "direccion": "direccion", "address": "direccion",
    "municipio": "municipio", "city": "municipio", "localidad": "municipio",
    "provincia": "provincia", "province": "provincia",
    "codigo_postal": "codigo_postal", "cp": "codigo_postal", "cod_postal": "codigo_postal",
    "postal_code": "codigo_postal", "zip": "codigo_postal",
    "lat": "lat", "latitud": "lat", "latitude": "lat",
    "lon": "lon", "lng": "lon", "longitud": "lon", "longitude": "lon",
    "web": "web", "url": "web", "website": "web",
}


def _to_float(v) -> float | None:
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None


def normalize(raw: dict, fuente: str) -> Ong | None:
    data = {}
    for k, v in raw.items():
        field = ALIASES.get(str(k).strip().lower())
        if field and v is not None:
            data[field] = str(v).strip()
    if not data.get("nombre") or not data.get("ambito"):
        return None
    if data.get("codigo_postal", "").isdigit():
        data["codigo_postal"] = data["codigo_postal"].zfill(5)  # 3001 -> 03001
    data["lat"] = _to_float(data.get("lat"))
    data["lon"] = _to_float(data.get("lon"))
    return Ong(fuente=fuente, **data)


def load_file(path: str | Path) -> list[Ong]:
    from ongfinder.loaders import csv_loader, json_loader, xml_loader
    path = Path(path)
    loaders = {".csv": csv_loader.load, ".json": json_loader.load, ".xml": xml_loader.load}
    try:
        return loaders[path.suffix.lower()](path)
    except KeyError:
        raise ValueError(f"Formato no soportado: {path.suffix}")
