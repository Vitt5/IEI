"""Extractor Comunitat Valenciana (fuente CSV)."""
from ongfinder.extractors.comun import DATA
import csv
from pyproj import Transformer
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

##ruta del dataset original (CSV) que se va a procesar
ORIGEN = DATA / "entidades_CV.csv"

UTM_A_GRADOS = Transformer.from_crs("EPSG:25830", "EPSG:4326", always_xy=True)

def leer_fuente() -> list[dict]:
    """PASO 1 (wrapper): lee el CSV y lo devuelve como lista de diccionarios."""
    file =  open(ORIGEN, encoding="utf-8")
    datos_csv = csv.DictReader(file)
    return list(datos_csv)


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

    try: 
        x = float(registro["x_25830"])
        y = float(registro["y_25830"])
        longitud, latitud = UTM_A_GRADOS.transform(x, y)

    except ValueError: # por si alguna esta mal puesta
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
    }
