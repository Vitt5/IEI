"""Extractor Catalunya (fuente XML)."""
from ongfinder.extractors.comun import DATA
import xml.etree.ElementTree as ET

ORIGEN = DATA / "Entitats_ONGD_pretty.xml"

# La provincia no viene en el XML: se saca de los 2 primeros dígitos del código postal
PREFIJO_A_PROVINCIA = {
    "08": "Barcelona",
    "17": "Girona",
    "25": "Lleida",
    "43": "Tarragona",
}


def leer_fuente() -> list[dict]:
    """PASO 1 (wrapper): lee el XML y lo devuelve como lista de diccionarios."""
    raiz = ET.parse(ORIGEN).getroot()
    registros = []
    for entitat in raiz:
        registro={}
        for hijo in entitat:
            registro[hijo.tag]=hijo.text or ""
        registros.append(registro)
    return registros


def mapear(registro: dict) -> dict | None:
    """PASO 2: convierte un registro del XML al esquema global. Devuelve None si no vale."""
    nombre = registro["nom_de_l_entitat"].strip()
    localidad = separar_palabras(registro["municipi"].strip())
    codigo_postal = registro["codi_postal"].strip()
    provincia = PREFIJO_A_PROVINCIA.get(codigo_postal[:2])   # None si el CP es de fuera de Catalunya

    if not nombre or not localidad or not provincia:
        return None

    return {
        "nombre": nombre,
        "ambito": None,           # no viene en el XML: lo asignará el bot de la IA desde main
        "direccion": separar_palabras(registro["adre_a"].strip()),
        "codigo_postal": codigo_postal,
        "longitud": None,         # no vienen en el XML: las busca bot_general desde main
        "latitud": None,
        "descripcion": registro["naturalesa"].strip(),
        "contacto": getContacto(registro),
        "url": registro["web"].strip(),
        "localidad": localidad,
        "provincia": provincia,
    }


# Une teléfono, móvil(es) y email con " // ", saltando los vacíos
def getContacto(registro: dict) -> str:
    contactos = []
    for campo in ["tel_fon", "tel_fon_m_bil", "correu_electr_nic"]:
        for valor in registro[campo].split("\n"):   # algunos campos traen 2 números en líneas distintas
            if valor.strip():
                contactos.append(valor.strip())
    return " // ".join(contactos)


# El XML viene sin espacios: mete uno antes de cada mayúscula pegada a la palabra anterior
# Ej.: "SantCugatdelVallès" -> "Sant Cugatdel Vallès"
def separar_palabras(texto: str) -> str:
    resultado = ""
    for i, letra in enumerate(texto):
        if i > 0 and letra.isupper() and (texto[i - 1].islower() or texto[i - 1].isdigit()):
            resultado += " "
        resultado += letra
    return resultado
