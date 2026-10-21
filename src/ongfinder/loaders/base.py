import hashlib
import re
from pathlib import Path

from ongfinder.loaders.provincias import PROVINCIAS, codigo_provincia, sin_acentos
from ongfinder.models import AMBITOS, Entidad, Localidad, Provincia

# Alias de columnas/campos de las distintas fuentes -> campo normalizado
ALIASES = {
    "name": "nombre", "nombre": "nombre",
    "ambito": "ambito", "tipo": "ambito", "sector": "ambito", "category": "ambito",
    "descripcion": "descripcion", "description": "descripcion",
    "direccion": "direccion", "address": "direccion",
    "localidad": "localidad", "municipio": "localidad", "city": "localidad",
    "provincia": "provincia", "province": "provincia",
    "codigo_postal": "codigo_postal", "cp": "codigo_postal", "cod_postal": "codigo_postal",
    "postal_code": "codigo_postal", "zip": "codigo_postal",
    "latitud": "latitud", "lat": "latitud", "latitude": "latitud",
    "longitud": "longitud", "lon": "longitud", "lng": "longitud", "longitude": "longitud",
    "url": "url", "web": "url", "website": "url",
    "contacto": "contacto", "telefono": "contacto", "email": "contacto", "phone": "contacto",
}

# Palabras clave -> valor del enum, para ámbitos que no vienen ya con el nombre oficial.
# El orden importa: lo más específico va primero ("salud mental" antes que "salud").
_AMBITO_CLAVES = (
    ("salud mental", "SALUD_MENTAL"), ("discapac", "DISCAPACIDAD"),
    ("mayores", "MAYORES"), ("tercera edad", "MAYORES"), ("envejec", "MAYORES"),
    ("infancia", "INFANCIA_Y_JUVENTUD"), ("juventud", "INFANCIA_Y_JUVENTUD"),
    ("menores", "INFANCIA_Y_JUVENTUD"), ("mujer", "MUJER"), ("igualdad", "MUJER"), ("genero", "MUJER"),
    ("migra", "MIGRACION"), ("refugi", "MIGRACION"),
    ("empleo", "EMPLEO_E_INSERCION_LABORAL"), ("laboral", "EMPLEO_E_INSERCION_LABORAL"),
    ("educa", "EDUCACION_Y_FORMACION"), ("formacion", "EDUCACION_Y_FORMACION"),
    ("salud", "SALUD_Y_ATENCION_SOCIOSANITARIA"), ("sanitari", "SALUD_Y_ATENCION_SOCIOSANITARIA"),
    ("voluntari", "VOLUNTARIADO_Y_PARTICIPACION_COMUNITARIA"),
    ("participacion", "VOLUNTARIADO_Y_PARTICIPACION_COMUNITARIA"),
    ("cultura", "CULTURA_Y_DESARROLLO_COMUNITARIO"), ("desarrollo comunitario", "CULTURA_Y_DESARROLLO_COMUNITARIO"),
    ("inclusion", "INCLUSION_SOCIAL"), ("exclusion", "INCLUSION_SOCIAL"), ("pobreza", "INCLUSION_SOCIAL"),
    ("social", "INCLUSION_SOCIAL"),
)


def _to_float(v) -> float | None:
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", sin_acentos(s).lower()).strip("-")


def normalize_ambito(texto: str) -> str | None:
    """Convierte el ámbito de la fuente a un valor de ambito_enum, o None si no encaja en ninguno."""
    t = " ".join(sin_acentos(texto).lower().replace("_", " ").split())
    if (exacto := t.upper().replace(" ", "_")) in AMBITOS:
        return exacto
    return next((v for clave, v in _AMBITO_CLAVES if clave in t), None)


def normalize(raw: dict) -> Entidad | None:
    data = {}
    for k, v in raw.items():
        field = ALIASES.get(sin_acentos(str(k)).strip().lower())
        if field and v is not None:
            data[field] = str(v).strip()
    cp = data.get("codigo_postal", "")
    if cp.isdigit():
        cp = data["codigo_postal"] = cp.zfill(5)  # 3001 -> 03001
    ambito = normalize_ambito(data.get("ambito", ""))
    loc_nombre = data.pop("localidad", "")
    prov_cod = codigo_provincia(data.pop("provincia", ""), cp)
    if not data.get("nombre") or not ambito or not loc_nombre or not prov_cod:
        return None

    provincia = Provincia(prov_cod, PROVINCIAS[prov_cod])
    localidad = Localidad(f"{prov_cod}-{_slug(loc_nombre)}"[:50], loc_nombre, provincia)
    # Código estable: la misma entidad (nombre + localidad) en otra fuente o importación se actualiza
    cod = hashlib.sha1(f"{_slug(data['nombre'])}|{localidad.codigo}".encode()).hexdigest()[:16]
    data["ambito"] = ambito
    data["latitud"] = _to_float(data.get("latitud"))
    data["longitud"] = _to_float(data.get("longitud"))
    return Entidad(cod_entidad=cod, localidad=localidad, **data)


def load_file(path: str | Path) -> list[Entidad]:
    from ongfinder.loaders import csv_loader, json_loader, xml_loader
    path = Path(path)
    loaders = {".csv": csv_loader.load, ".json": json_loader.load, ".xml": xml_loader.load}
    try:
        return loaders[path.suffix.lower()](path)
    except KeyError:
        raise ValueError(f"Formato no soportado: {path.suffix}")
