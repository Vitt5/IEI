"""Extractor Comunitat Valenciana (CSV). Mapping: plantillaMappings_CV."""
import csv
import math
from pathlib import Path

from ongfinder.extractors.common import Extraction, clean, make_record
from ongfinder.extractors.validation import depurar
from ongfinder.bots.enriquecimiento_bot import enriquecer_pendientes, cerrar_bot

# sector (origen) -> E.ambito (global)
SECTOR_A_AMBITO = {
    "PERSONAS MAYORES": "MAYORES",
    "PERSONAS CON DISCAPACIDAD": "DISCAPACIDAD",
    "PERSONAS CON ENFERMEDAD MENTAL": "SALUD_MENTAL",
    "INFANCIA": "INFANCIA_Y_JUVENTUD",
    "MUJERES": "MUJER",
    "PERSONAS MIGRANTES": "MIGRACION",
    "POBLACIÓN EN GENERAL Y COLECTIVOS SOCIALMENTE DESFAVORECIDOS": "INCLUSION_SOCIAL",
}


def utm30_a_wgs84(x: float, y: float) -> tuple[float, float]:
    """ETRS89 / UTM 30N (EPSG:25830) -> (latitud, longitud) en grados WGS84.

    Serie de Krüger; ETRS89 y WGS84 difieren menos de 1 m, irrelevante aquí.
    """
    a, f, k0, lon0 = 6378137.0, 1 / 298.257222101, 0.9996, math.radians(-3)
    n = f / (2 - f)
    A = a / (1 + n) * (1 + n**2 / 4 + n**4 / 64)
    beta = (n / 2 - 2 * n**2 / 3 + 37 * n**3 / 96, n**2 / 48 + n**3 / 15, 17 * n**3 / 480)
    delta = (2 * n - 2 * n**2 / 3 - 2 * n**3, 7 * n**2 / 3 - 8 * n**3 / 5, 56 * n**3 / 15)
    xi, eta = y / (k0 * A), (x - 500000) / (k0 * A)
    xi_p = xi - sum(b * math.sin(2 * j * xi) * math.cosh(2 * j * eta) for j, b in enumerate(beta, 1))
    eta_p = eta - sum(b * math.cos(2 * j * xi) * math.sinh(2 * j * eta) for j, b in enumerate(beta, 1))
    chi = math.asin(math.sin(xi_p) / math.cosh(eta_p))
    lat = chi + sum(d * math.sin(2 * j * chi) for j, d in enumerate(delta, 1))
    lon = lon0 + math.atan2(math.sinh(eta_p), math.cos(xi_p))
    return math.degrees(lat), math.degrees(lon)


def _contacto(telefono: str, email: str) -> str:
    telefono = "" if telefono == "0" else telefono
    return f"{telefono}//{email}" if telefono or email else ""


def extract(path: str | Path) -> Extraction:
    out = Extraction(fuente="CV")
    with open(path, newline="", encoding="utf-8-sig") as f:
        for fila, row in enumerate(csv.DictReader(f), 1):
            out.total += 1
            ambito = SECTOR_A_AMBITO.get(clean(row["sector"]))
            if not ambito:
                out.reject(fila, "sector sin ámbito en el mapping", row, repr(row["sector"]))
                continue
            nombre = clean(row["nombre"])
            if not nombre:
                out.reject(fila, "valor faltante: nombre", row)
                continue
            try:
                lat, lon = utm30_a_wgs84(float(row["x_25830"]), float(row["y_25830"]))
            except (TypeError, ValueError):
                lat = lon = None
            out.add(fila, make_record(
                nombre=nombre, ambito=ambito, direccion=clean(row["domici"]),
                longitud=lon, latitud=lat,  # codigo_postal: lo rellena el bot a partir de las coordenadas
                descripcion=clean(row["clasificacion"]),
                contacto=_contacto(clean(row["telefono"]), clean(row["email"])),
                localidad=clean(row["municipio"]), provincia=clean(row["provincia"]),
                fuente="CV",
            ))
    try:
        enriquecer_pendientes(out)        
    finally:
        cerrar_bot()

        
    return depurar(out)
