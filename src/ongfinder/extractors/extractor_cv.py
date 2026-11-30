"""Extractor Comunitat Valenciana (fuente CSV, recibida en JSON a través del wrapper CV)."""
import requests
from pyproj import Transformer

from ongfinder import config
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


def motivo_descarte_mapeo(registro: dict) -> str | None:
    """Devuelve el motivo por el que un registro no se puede mapear, o None si es válido."""
    nombre = registro.get("nombre", "").strip()
    if not nombre:
        return "sin nombre / denominación vacía"
    localidad = registro.get("municipio", "").strip()
    if not localidad:
        return "sin localidad / municipio"
    provincia = registro.get("provincia", "").strip()
    if not provincia:
        return "sin provincia"
    sector = registro.get("sector", "").strip()
    if not sector:
        return "sin sector / ámbito"
    if sector not in SECTOR_A_AMBITO:
        return f"sector/ámbito no contemplado ({sector})"
    if not registro.get("telefono", "").strip() and not registro.get("email", "").strip():
        return "sin datos de contacto (teléfono o email)"
    return None


def mapear(registro: dict) -> dict | None:
    """PASO 2: convierte un registro del CSV al esquema global. Devuelve None si no vale."""
    # TODO
    nombre = registro["nombre"].strip()
    localidad = registro["municipio"].strip()
    provincia = registro["provincia"].strip()
    ambito = SECTOR_A_AMBITO.get(registro["sector"])

    if not nombre or not localidad or not provincia or ambito is None:
        return None

    if not registro["telefono"] and not registro["email"]:
        return None
    
    contacto =  registro["telefono"].strip() + " // " + registro["email"].strip()

    reparaciones = []
    try:
        x = float(registro["x_25830"])
        y = float(registro["y_25830"])
        longitud, latitud = UTM_A_GRADOS.transform(x, y)

        if LAT_MIN <= latitud <= LAT_MAX and LON_MIN <= longitud <= LON_MAX:
            reparaciones.append(f"coordenadas UTM ({x:.0f}, {y:.0f}) convertidas a grados "
                                f"(lat {latitud:.6f}, lon {longitud:.6f})")
        else:
            reparaciones.append(f"coordenadas UTM ({x:.0f}, {y:.0f}) fuera de la Comunitat Valenciana "
                                f"(lat {latitud:.2f}, lon {longitud:.2f}): se descartan y se obtendrán "
                                f"a partir de la dirección")
            longitud, latitud = None, None

    except ValueError:  # vacías o no numéricas
        reparaciones.append(f"coordenadas UTM vacías o no numéricas "
                            f"(x='{registro['x_25830']}', y='{registro['y_25830']}'): "
                            f"se obtendrán a partir de la dirección")
        longitud, latitud = None, None

    return {
        "nombre": nombre,
        "ambito": ambito,
        "direccion": registro["domici"].strip(),
        "codigo_postal": "",      # no viene en el CSV
        "longitud": longitud,         
        "latitud": latitud,
        "descripcion": registro["clasificacion"],
        "contacto": contacto,
        "url": "",                # Se deja vacio no es indispensable
        "localidad": localidad,
        "provincia": provincia,
        "reparaciones": reparaciones,   # no va a la BD: main.py lo muestra por pantalla
    }
