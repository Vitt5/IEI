"""Cosas que comparten los tres extractores."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[3] / "data"
SALIDA = DATA / "extraidos"

# Campos de cada registro del esquema global (lo que espera la BD)
CAMPOS = ["nombre", "ambito", "direccion", "codigo_postal", "longitud", "latitud",
          "descripcion", "contacto", "url", "localidad", "provincia"]


# Campos de trabajo que solo se muestran por terminal: no se escriben en los JSON
SOLO_TERMINAL = {"reparaciones", "orig_idx", "municipi_origen", "cp_por_scraping"}


def guardar_json(datos, nombre_fichero: str) -> None:
    """Guarda una lista de diccionarios en data/extraidos/<nombre_fichero>.

    Quita los campos de SOLO_TERMINAL (las reparaciones se informan por pantalla en main.py)."""
    datos = [{k: v for k, v in d.items() if k not in SOLO_TERMINAL} if isinstance(d, dict) else d
             for d in datos]
    SALIDA.mkdir(parents=True, exist_ok=True)
    with open(SALIDA / nombre_fichero, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# Utilidades compartidas para los criterios de búsqueda (localidad, provincia, coordenadas)
# ---------------------------------------------------------------------------
import re as _re

_ARTICULO_FINAL = _re.compile(r"\s*\((L'|El|La|Els|Les|Los|Las)\)\s*$", _re.IGNORECASE)
# Artículo suelto al final, sin paréntesis: "Oliva La" (así viene La Oliva en el JSON de Canarias).
# Solo con la primera letra en mayúscula, para no tocar palabras normales que acaben en "la".
_ARTICULO_SUELTO = _re.compile(r"^(.+?)\s+(El|La|Los|Las)$")


def articulo_delante(nombre: str) -> str:
    """Pasa el artículo del final al principio: 'Laguna (La)' -> 'La Laguna',
    "Hospitalet de Llobregat(L')" -> "L'Hospitalet de Llobregat", 'Oliva La' -> 'La Oliva'.
    Si no hay artículo, no cambia nada."""
    m = _ARTICULO_FINAL.search(nombre)
    if not m:
        suelto = _ARTICULO_SUELTO.match(nombre)
        return f"{suelto.group(2)} {suelto.group(1)}" if suelto else nombre
    articulo = m.group(1)
    articulo = articulo[0].upper() + articulo[1:].lower()
    base = nombre[:m.start()].strip()
    return f"{articulo}{base}" if articulo.endswith("'") else f"{articulo} {base}"


# Rectángulo aproximado (lat_min, lat_max, lon_min, lon_max) de cada provincia, con el nombre que
# usa cada fuente. Sirve para descartar coordenadas del scraper que caen fuera de su provincia.
CAJAS_PROVINCIA = {
    "Alacant/Alicante": (37.80, 39.00, -1.20, 0.30),
    "Castelló/Castellón": (39.65, 40.85, -0.95, 0.60),
    "València/Valencia": (38.65, 40.25, -1.55, 0.05),
    "Las Palmas": (27.60, 29.50, -15.90, -13.30),
    "Santa Cruz de Tenerife": (27.60, 28.90, -18.20, -16.00),
    "Barcelona": (41.15, 42.35, 1.35, 2.80),
    "Girona": (41.60, 42.50, 1.70, 3.35),
    "Lleida": (41.25, 42.90, 0.30, 1.90),
    "Tarragona": (40.50, 41.60, 0.15, 1.70),
}


def coordenadas_en_provincia(latitud: float, longitud: float, provincia: str) -> bool:
    """True si (lat, lon) cae dentro del rectángulo de la provincia (o si la provincia no está en la tabla)."""
    caja = CAJAS_PROVINCIA.get(provincia)
    if caja is None:
        return True
    lat_min, lat_max, lon_min, lon_max = caja
    return lat_min <= latitud <= lat_max and lon_min <= longitud <= lon_max
