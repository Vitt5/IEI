"""Extractor Comunitat Valenciana (fuente CSV, recibida en JSON a través del wrapper CV)."""
import csv
import re
from collections import Counter, defaultdict
from functools import lru_cache

import requests
from pyproj import Transformer

from ongfinder import config
from ongfinder.extractors.comun import DATA
##Mappeo del enum del dataset original a los ambitos del esquema global
SECTOR_A_AMBITO = {
    "PERSONAS MAYORES": "MAYORES",
    "PERSONAS CON DISCAPACIDAD": "DISCAPACIDAD",
    "PERSONAS CON ENFERMEDAD MENTAL": "SALUD_MENTAL",
    "INFANCIA": "INFANCIA_Y_JUVENTUD",
    "MUJERES": "MUJER",
    "PERSONAS MIGRANTES": "MIGRACION",
    "POBLACIÓN EN GENERAL Y COLECTIVOS SOCIALMENTE DESFAVORECIDOS": "INCLUSION_SOCIAL",
}

# Prefijo del CP -> provincia, escrita exactamente igual que en el CSV
PREFIJO_A_PROVINCIA = {
    "03": "Alacant/Alicante",
    "12": "Castelló/Castellón",
    "46": "València/Valencia",
}
PREFIJOS_CP = tuple(PREFIJO_A_PROVINCIA)  

# Criterios de búsqueda que esta fuente NO trae nunca. Obtenerlos (scraping o IA) es la
# transformación normal de la fuente, no la reparación de un error, así que no se informan como
# reparación (G7). Si falta un dato que la fuente sí suele traer, eso sí se informa.
CAMPOS_QUE_NO_TRAE = ("codigo_postal",)            # el CSV no trae CP: lo obtiene el bot

UTM_A_GRADOS = Transformer.from_crs("EPSG:25830", "EPSG:4326", always_xy=True)
# Rectángulo que contiene la Comunitat Valenciana (con algo de margen)
LAT_MIN, LAT_MAX = 37.8, 40.8
LON_MIN, LON_MAX = -1.6, 0.8


def leer_fuente() -> list[dict]:
    """PASO 1: pide al wrapper CV los datos de la fuente (ya en JSON, una fila del CSV por objeto)."""
    url = f"{config.WRAPPER_CV_URL}/entidades"
    try:
        respuesta = requests.get(url, timeout=60)
    except requests.ConnectionError as e:
        raise RuntimeError(f"No se puede conectar con el wrapper CV en {url}. "
                           f"¿Está arrancado? (uvicorn ongfinder.wrappers.wrapper_cv:app "
                           f"--port 8001 --app-dir src)") from e
    respuesta.raise_for_status()  # 503 del wrapper (CSV no encontrado/ilegible) -> excepción
    return respuesta.json()


_WKT = re.compile(r"POINT\s*\(\s*(\S+)\s+(\S+)\s*\)", re.IGNORECASE)


def _numero(texto) -> float:
    """Convierte un texto a número aceptando coma decimal ('4333847,00' -> 4333847.0).
    Lanza ValueError si está vacío o no es numérico."""
    return float(str(texto or "").strip().replace(",", "."))


def provincia_por_ine(registro: dict) -> str | None:
    """Provincia según los 2 primeros dígitos del código INE del municipio (03 Alicante, 12 Castellón, 46 Valencia)."""
    ine = (registro.get("cod_ine_mun") or "").strip()
    if not ine.isdigit():
        return None
    return PREFIJO_A_PROVINCIA.get(ine.zfill(5)[:2])


# CSV completo de la CV (el de la Entrega 1). NO se carga en la BD: solo se usa como tabla de
# consulta código INE -> nombre del municipio, igual que el XML completo en Cataluña.
FICHERO_REFERENCIA = DATA / "datosCompletos" / "entidades_CV.csv"


def _ine(registro: dict) -> str:
    """Código INE del municipio con 5 cifras ('3065' -> '03065'), o '' si no es numérico."""
    ine = (registro.get("cod_ine_mun") or "").strip()
    return ine.zfill(5) if ine.isdigit() else ""


@lru_cache(maxsize=1)
def municipio_por_ine() -> dict[str, str]:
    """Código INE -> nombre del municipio, el que más se repite en el CSV completo.

    Ej.: '03065' -> 'Elx/Elche', '12040' -> 'Castelló de la Plana'. Sirve para:
      - rellenar el municipio cuando viene vacío (Elche venía sin municipio, solo con el INE);
      - que un mismo municipio se escriba siempre igual y no se creen dos localidades en la BD
        ('Castellón de la Plana' y 'Castelló de la Plana' tienen el mismo INE 12040)."""
    votos: dict[str, Counter] = defaultdict(Counter)
    try:
        with open(FICHERO_REFERENCIA, encoding="utf-8-sig", newline="") as f:
            for fila in csv.DictReader(f):
                ine = _ine(fila)
                municipio = (fila.get("municipio") or "").strip()
                if ine and municipio:
                    votos[ine][municipio] += 1
    except OSError:
        return {}   # sin fichero de referencia se usa el municipio tal como venga
    return {ine: c.most_common(1)[0][0] for ine, c in votos.items()}


def motivo_descarte_mapeo(registro: dict) -> str | None:
    """Devuelve el motivo por el que un registro no se puede mapear, o None si es válido.

    Solo se rechaza por nombre o por criterios de búsqueda (localidad, provincia, ámbito).
    El contacto NO es criterio de búsqueda: que falte no es motivo de rechazo."""
    if not (registro.get("nombre") or "").strip():
        return "sin nombre / denominación vacía"
    if not (registro.get("municipio") or "").strip() and _ine(registro) not in municipio_por_ine():
        return "sin localidad / municipio (ni en el campo municipio ni en el código INE)"
    if not (registro.get("provincia") or "").strip() and provincia_por_ine(registro) is None:
        return "sin provincia (ni en el campo provincia ni en el código INE)"
    sector = (registro.get("sector") or "").strip()
    if not sector:
        return "sin sector / ámbito"
    if sector not in SECTOR_A_AMBITO:
        return f"sector/ámbito no contemplado ({sector})"
    return None


def _coordenadas_utm(registro: dict, reparaciones: list[str]) -> tuple[float, float] | None:
    """Saca (x, y) en EPSG:25830. Repara la coma decimal y, si falta x o y, las toma del WKT."""
    wkt = _WKT.search(registro.get("WKT") or "")
    valores = []
    for campo, pos in (("x_25830", 1), ("y_25830", 2)):
        original = (registro.get(campo) or "").strip()
        try:
            valor = _numero(original)
            if "," in original:
                reparaciones.append(f"{campo} con coma decimal ('{original}') -> {valor:.0f}")
        except ValueError:
            try:
                valor = _numero(wkt.group(pos)) if wkt else None
            except ValueError:
                valor = None
            if valor is None:
                return None
            reparaciones.append(f"{campo} vacío o no numérico ('{original}') -> {valor:.0f} tomado del WKT")
        valores.append(valor)
    return valores[0], valores[1]


def mapear(registro: dict) -> dict | None:
    """PASO 2: convierte un registro del CSV al esquema global. Devuelve None si no vale."""
    if motivo_descarte_mapeo(registro) is not None:
        return None

    nombre = registro["nombre"].strip()
    ambito = SECTOR_A_AMBITO[registro["sector"].strip()]
    reparaciones = []

    # Localidad: el nombre que corresponde a su código INE. Repara el municipio vacío (Elche,
    # INE 03065) y unifica las formas distintas del mismo municipio (Castellón/Castelló, INE 12040)
    localidad = (registro.get("municipio") or "").strip()
    oficial = municipio_por_ine().get(_ine(registro))
    if oficial and oficial != localidad:
        if localidad:
            reparaciones.append(f"municipio '{localidad}' escrito de otra forma -> '{oficial}' "
                                f"(nombre del código INE {_ine(registro)})")
        else:
            reparaciones.append(f"municipio vacío -> '{oficial}' (deducido del código INE {_ine(registro)})")
        localidad = oficial

    # Provincia: manda el código INE del municipio (CV4: Dénia 03063 venía como 'València/Valencia')
    provincia = (registro.get("provincia") or "").strip()
    provincia_ine = provincia_por_ine(registro)
    if provincia_ine and provincia_ine != provincia:
        if provincia:
            reparaciones.append(f"provincia '{provincia}' incoherente con el código INE "
                                f"{_ine(registro)} -> {provincia_ine}")
        else:
            reparaciones.append(f"provincia vacía -> {provincia_ine} (deducida del código INE {_ine(registro)})")
        provincia = provincia_ine

    partes = [p for p in ((registro.get("telefono") or "").strip(), (registro.get("email") or "").strip()) if p]
    contacto = " // ".join(partes)

    longitud, latitud = None, None
    utm = _coordenadas_utm(registro, reparaciones)
    if utm is None:
        reparaciones.append("coordenadas UTM vacías o no numéricas (ni en x/y ni en el WKT): "
                            "se obtendrán a partir de la dirección")
    else:
        x, y = utm
        lon, lat = UTM_A_GRADOS.transform(x, y)
        if LAT_MIN <= lat <= LAT_MAX and LON_MIN <= lon <= LON_MAX:
            longitud, latitud = lon, lat
        else:
            reparaciones.append(f"coordenadas UTM ({x:.0f}, {y:.0f}) fuera de la Comunitat Valenciana "
                                f"(lat {lat:.2f}, lon {lon:.2f}): se descartan y se obtendrán "
                                f"a partir de la dirección")

    return {
        "nombre": nombre,
        "ambito": ambito,
        "direccion": (registro.get("domici") or "").strip(),
        "codigo_postal": "",      # no viene en el CSV: lo obtiene el bot
        "longitud": longitud,
        "latitud": latitud,
        "descripcion": (registro.get("clasificacion") or "").strip(),
        "contacto": contacto,
        "url": "",
        "localidad": localidad,
        "provincia": provincia,
        "reparaciones": reparaciones,   # no va a la BD: main.py lo muestra por pantalla
    }
