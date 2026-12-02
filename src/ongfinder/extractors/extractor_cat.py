"""Extractor Catalunya (fuente XML, recibida en JSON a través del wrapper CAT)."""
import re
import requests

from ongfinder import config

# La provincia no viene en el XML: se saca de los 2 primeros dígitos del código postal
PREFIJO_A_PROVINCIA = {
    "08": "Barcelona",
    "17": "Girona",
    "25": "Lleida",
    "43": "Tarragona",
}
# Primeros 2 dígitos del CP de la comunidad. Un CP que no empiece así se descarta en main.py
PREFIJOS_CP = tuple(PREFIJO_A_PROVINCIA)


def leer_fuente() -> list[dict]:
    """PASO 1: pide al wrapper CAT los datos de la fuente (ya en JSON, una <entitat> por objeto)."""
    url = f"{config.WRAPPER_CAT_URL}/entidades"
    try:
        respuesta = requests.get(url, timeout=60)
    except requests.ConnectionError as e:
        raise RuntimeError(f"No se puede conectar con el wrapper CAT en {url}. "
                           f"¿Está arrancado? (uvicorn ongfinder.wrappers.wrapper_cat:app "
                           f"--port 8002 --app-dir src)") from e
    respuesta.raise_for_status()  # 503 del wrapper (XML no encontrado/ilegible) -> excepción
    return respuesta.json()


def motivo_descarte_mapeo(registro: dict) -> str | None:
    """Devuelve el motivo por el que un registro no se puede mapear, o None si es válido."""
    nombre = registro.get("nom_de_l_entitat", "").strip()
    if not nombre:
        return "sin nombre / denominación vacía"
    localidad = separar_palabras(registro.get("municipi", "").strip())
    if not localidad:
        return "sin localidad / municipio"
    codigo_postal = registro.get("codi_postal", "").strip()
    provincia = PREFIJO_A_PROVINCIA.get(codigo_postal[:2])
    if not provincia:
        if not codigo_postal:
            return "sin código postal"
        if not re.fullmatch(r"\d{5}", codigo_postal):
            return f"código postal mal formado ({codigo_postal})"
        return f"código postal de otra comunidad o prefijo no catalán ({codigo_postal})"
    return None


def mapear(registro: dict) -> dict | None:
    """PASO 2: convierte un registro del XML al esquema global. Devuelve None si no vale."""
    nombre = registro["nom_de_l_entitat"].strip()
    municipi = registro["municipi"].strip()
    localidad = separar_palabras(municipi)
    adreca = registro["adre_a"].strip()
    direccion = separar_palabras(adreca)
    codigo_postal = registro["codi_postal"].strip()
    provincia = PREFIJO_A_PROVINCIA.get(codigo_postal[:2])   # None si el CP es de fuera de Catalunya

    if not nombre or not localidad or not provincia:
        return None

    # Se informa de cada campo al que se le han separado las palabras
    reparaciones = []
    for campo, original, separado in [("localidad", municipi, localidad), ("direccion", adreca, direccion)]:
        if original != separado:
            reparaciones.append(f"{campo} '{original}' venía con las palabras juntas -> '{separado}' "
                                f"(se asume que cada mayúscula marca el inicio de una palabra)")

    return {
        "nombre": nombre,
        "ambito": None,           # no viene en el XML: lo asignará el bot de la IA desde main
        "direccion": direccion,
        "codigo_postal": codigo_postal,
        "longitud": None,         # no vienen en el XML: las busca bot_general desde main
        "latitud": None,
        "descripcion": registro["naturalesa"].strip(),
        "contacto": getContacto(registro),
        "url": registro["web"].strip(),
        "localidad": localidad,
        "provincia": provincia,
        "reparaciones": reparaciones,   # no va a la BD: main.py lo muestra por pantalla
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
