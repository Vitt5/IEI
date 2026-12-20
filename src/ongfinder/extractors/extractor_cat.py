"""Extractor Catalunya (fuente XML, recibida en JSON a través del wrapper CAT)."""
import re
import xml.etree.ElementTree as ET
from collections import Counter
from functools import lru_cache

import requests

from ongfinder import config
from ongfinder.extractors.comun import DATA, articulo_delante

# La provincia no viene en el XML: se saca de los 2 primeros dígitos del código postal
PREFIJO_A_PROVINCIA = {
    "08": "Barcelona",
    "17": "Girona",
    "25": "Lleida",
    "43": "Tarragona",
}
# Primeros 2 dígitos del CP de la comunidad. Un CP que no empiece así se descarta en main.py
PREFIJOS_CP = tuple(PREFIJO_A_PROVINCIA)

# Criterios de búsqueda que esta fuente NO trae nunca. Obtenerlos (scraping o IA) es la
# transformación normal de la fuente, no la reparación de un error, así que no se informan como
# reparación (G7). Si falta un dato que la fuente sí suele traer, eso sí se informa.
CAMPOS_QUE_NO_TRAE = ("coordenadas", "ambito")   # el XML no trae coordenadas ni ámbito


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


# Fichero completo de Cataluña: se usa como tabla municipio -> provincia (el XML no trae provincia)
FICHERO_MUNICIPIOS = DATA / "datosCompletos" / "Entitats_ONGD_pretty.xml"


def _clave(municipi: str) -> str:
    """Clave para comparar municipios aunque vengan sin espacios: solo letras, en minúscula."""
    return "".join(c for c in municipi.lower() if c.isalpha())


@lru_cache(maxsize=1)
def _referencia_municipios() -> tuple[dict[str, str], dict[str, set[str]]]:
    """Lee el fichero completo y devuelve dos tablas, por municipio:
      - provincia, por mayoría del prefijo del CP (el XML no trae campo provincia);
      - los 3 primeros dígitos habituales de sus CP (p. ej. Barcelona -> {'080'}). Solo cuentan los
        que suponen al menos el 25 % de sus registros (el fichero tiene algún CP mal puesto) y solo
        se rellena para municipios con 3 registros o más, para no decidir con un único dato.
    """
    votos: dict[str, Counter] = {}
    try:
        for entitat in ET.parse(FICHERO_MUNICIPIOS).getroot():
            municipi = (entitat.findtext("municipi") or "").strip()
            cp = (entitat.findtext("codi_postal") or "").strip()
            if municipi and re.fullmatch(r"\d{5}", cp) and cp[:2] in PREFIJO_A_PROVINCIA:
                votos.setdefault(_clave(municipi), Counter())[cp] += 1
    except (OSError, ET.ParseError):
        return {}, {}
    provincias, prefijos = {}, {}
    for mun, cps in votos.items():
        por_provincia = Counter()
        for cp, n in cps.items():
            por_provincia[PREFIJO_A_PROVINCIA[cp[:2]]] += n
        provincia = por_provincia.most_common(1)[0][0]
        provincias[mun] = provincia
        total = sum(cps.values())
        if total >= 3:
            por_prefijo = Counter()
            for cp, n in cps.items():
                por_prefijo[cp[:3]] += n
            prefijos[mun] = {pre for pre, n in por_prefijo.items() if n / total >= 0.25}
    return provincias, prefijos


@lru_cache(maxsize=1)
def _nombres_y_cps() -> tuple[dict[str, str], dict[str, str]]:
    """Del mismo fichero completo saca otras dos tablas:
      - clave del municipio -> forma en que más se escribe ('barcelona' -> 'Barcelona'), para que
        'BARCELONA' y 'Barcelona' no acaben como dos localidades distintas en la BD (G10);
      - CP -> municipio, solo para los CP que en el fichero son de UN único municipio
        ('17495' -> 'Palau-saverdera'). Sirve para reparar un registro que llega sin municipio."""
    nombres: dict[str, Counter] = {}
    por_cp: dict[str, set[str]] = {}
    try:
        for entitat in ET.parse(FICHERO_MUNICIPIOS).getroot():
            municipi = (entitat.findtext("municipi") or "").strip()
            cp = (entitat.findtext("codi_postal") or "").strip()
            if municipi:
                nombres.setdefault(_clave(municipi), Counter())[municipi] += 1
                if re.fullmatch(r"\d{5}", cp):
                    por_cp.setdefault(cp, set()).add(municipi)
    except (OSError, ET.ParseError):
        return {}, {}
    canonicos = {k: c.most_common(1)[0][0] for k, c in nombres.items()}
    cp_unico = {cp: canonicos[_clave(next(iter(m)))] for cp, m in por_cp.items()
                if len({_clave(x) for x in m}) == 1}
    return canonicos, cp_unico


def municipi_canonico(municipi: str) -> str:
    """'BARCELONA' -> 'Barcelona' (la forma habitual del fichero completo). Si el municipio no está
    en el fichero y viene todo en mayúsculas, se pone en mayúscula solo la primera letra de cada palabra."""
    canonico = _nombres_y_cps()[0].get(_clave(municipi))
    if canonico:
        return canonico
    return municipi.title() if municipi.isupper() else municipi


def municipi_del_registro(registro: dict) -> tuple[str, str | None]:
    """Devuelve (municipio, reparación o None). Si el registro no trae municipio pero su CP es de un
    único municipio en el fichero completo, se toma ese (Codenaf: sin municipio, CP 17495 ->
    Palau-saverdera). Si el CP es de varios municipios o no se conoce, se devuelve ''."""
    municipi = (registro.get("municipi") or "").strip()
    if municipi:
        return municipi, None
    cp = re.sub(r"[\s\-.]", "", registro.get("codi_postal") or "")
    if re.fullmatch(r"\d{4}", cp):
        cp = "0" + cp
    deducido = _nombres_y_cps()[1].get(cp)
    if deducido:
        return deducido, f"municipio vacío -> '{nombre_municipio(deducido)}' (deducido del código postal {cp})"
    return "", None


def tabla_municipios() -> dict[str, str]:
    """Municipio -> provincia. Así la provincia sale del MUNICIPIO y no del CP del registro,
    que puede venir mal (CAT6: Quepo traía CP 17012 de Girona con municipio Barcelona)."""
    return _referencia_municipios()[0]


def motivo_descarte_completado(registro: dict) -> str | None:
    """Tras el bot: comprueba que el CP obtenido por scraping es de ese municipio.

    Si la dirección es ambigua (p. ej. hay una calle con el mismo nombre en otra ciudad) el
    scraper devuelve un punto de otro municipio, y su CP lo delata. En ese caso se rechaza con
    motivo en vez de cargar un CP y unas coordenadas erróneos (CAT6: Quepo salió en Terrassa)."""
    if not registro.get("cp_por_scraping"):
        return None
    conocidos = _referencia_municipios()[1].get(_clave(registro.get("municipi_origen") or ""))
    cp = registro["codigo_postal"]
    if conocidos and cp and cp[:3] not in conocidos:
        return (f"el código postal obtenido por scraping ({cp}) no es de {registro['localidad']}: "
                f"la dirección no se ha podido localizar con seguridad")
    return None


def normalizar_cp(cp: str, reparaciones: list[str]) -> str:
    """Arregla el CP que trae la fuente:
      - quita espacios, guiones y puntos en medio ('25 600' -> '25600', '43-870' -> '43870');
      - CP de 4 cifras -> se le añade el 0 inicial (CAT4: '8006' -> '08006')."""
    cp = cp.strip()
    sin_separadores = re.sub(r"[\s\-.]", "", cp)
    if sin_separadores != cp and re.fullmatch(r"\d{4,5}", sin_separadores):
        reparaciones.append(f"código postal '{cp}' con separadores -> '{sin_separadores}'")
        cp = sin_separadores
    if re.fullmatch(r"\d{4}", cp):
        reparaciones.append(f"código postal de 4 cifras ('{cp}') -> '0{cp}' (se había perdido el 0 inicial)")
        return "0" + cp
    return cp


def provincia_y_cp(registro: dict, reparaciones: list[str]) -> tuple[str | None, str]:
    """Decide provincia y CP. Si el CP no cuadra con el municipio, se deja vacío para que el bot
    lo obtenga por scraping a partir de la dirección (CAT5 ADESOX 99033, CAT6 Quepo 17012)."""
    cp = normalizar_cp(registro.get("codi_postal") or "", reparaciones)
    prov_cp = PREFIJO_A_PROVINCIA.get(cp[:2]) if re.fullmatch(r"\d{5}", cp) else None
    prov_mun = tabla_municipios().get(_clave(municipi_del_registro(registro)[0]))

    if prov_mun is None:          # municipio desconocido: solo queda el CP
        return prov_cp, cp
    if prov_cp is None and cp:
        reparaciones.append(f"código postal '{cp}' no válido para Cataluña -> se obtendrá por scraping "
                            f"a partir de la dirección (provincia {prov_mun} por el municipio)")
        return prov_mun, ""
    if prov_cp is not None and prov_cp != prov_mun:
        reparaciones.append(f"código postal {cp} es de {prov_cp}, pero el municipio es de {prov_mun} "
                            f"-> provincia {prov_mun}; el CP se obtendrá por scraping a partir de la dirección")
        return prov_mun, ""
    return prov_mun, cp


def motivo_descarte_mapeo(registro: dict) -> str | None:
    """Devuelve el motivo por el que un registro no se puede mapear, o None si es válido."""
    if not (registro.get("nom_de_l_entitat") or "").strip():
        return "sin nombre / denominación vacía"
    if not municipi_del_registro(registro)[0]:
        return "sin localidad / municipio (y su código postal no permite deducirlo)"
    provincia, _ = provincia_y_cp(registro, [])
    if provincia is None:
        cp = (registro.get("codi_postal") or "").strip()
        if not cp:
            return "sin código postal ni municipio conocido para deducir la provincia"
        return f"código postal no catalán ({cp}) y municipio desconocido: no se puede deducir la provincia"
    return None


def mapear(registro: dict) -> dict | None:
    """PASO 2: convierte un registro del XML al esquema global. Devuelve None si no vale."""
    if motivo_descarte_mapeo(registro) is not None:
        return None

    nombre = registro["nom_de_l_entitat"].strip()
    reparaciones = []
    municipi, reparacion = municipi_del_registro(registro)   # sin municipio -> por el CP
    if reparacion:
        reparaciones.append(reparacion)
    # Forma habitual del municipio ('BARCELONA' -> 'Barcelona') y después espacios y artículo
    localidad = nombre_municipio(municipi_canonico(municipi))
    adreca = (registro.get("adre_a") or "").strip()
    direccion = limpiar_direccion(adreca)
    provincia, codigo_postal = provincia_y_cp(registro, reparaciones)

    # Separar palabras y poner el artículo delante ("SantaColomadeGramenet", "Masnou(El)") es la
    # transformación normal del XML, que viene siempre sin espacios: no se informa como reparación
    # (G7). La dirección tampoco, porque no es criterio de búsqueda (R4). Sí se informa un nombre
    # de municipio mal escrito, como 'BARCELONA' en mayúsculas, que crearía otra localidad (G10).
    if not reparacion and municipi_canonico(municipi) != municipi:
        motivo = "en mayúsculas" if municipi.isupper() else "escrita de otra forma"
        reparaciones.append(f"localidad '{municipi}' venía {motivo} -> '{localidad}'")

    return {
        "nombre": nombre,
        "ambito": None,           # no viene en el XML: lo asignará el bot de la IA
        "direccion": direccion,
        "codigo_postal": codigo_postal,   # "" -> lo obtiene el bot
        "longitud": None,         # no vienen en el XML: las busca bot_general
        "latitud": None,
        "descripcion": (registro.get("naturalesa") or "").strip(),
        "contacto": getContacto(registro),
        "url": (registro.get("web") or "").strip(),
        "localidad": localidad,
        "provincia": provincia,
        "reparaciones": reparaciones,   # no va a la BD: main.py lo muestra por pantalla
        "municipi_origen": municipi,    # no va a la BD: para comprobar el CP que obtenga el bot
    }


# Une teléfono, móvil(es) y email con " // ", saltando los vacíos
def getContacto(registro: dict) -> str:
    contactos = []
    for campo in ["tel_fon", "tel_fon_m_bil", "correu_electr_nic"]:
        for valor in (registro.get(campo) or "").split("\n"):   # algunos campos traen 2 números en líneas distintas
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


# Partículas que quedan pegadas al final de una palabra cuando el XML pierde los espacios
# ("SantaColomadeGramenet" -> "Santa Colomade Gramenet" -> "Santa Coloma de Gramenet").
# Se comprueban en este orden (las largas primero).
_PARTICULAS = [("dels", "dels"), ("dela", "de la"), ("del", "del"), ("de", "de"),
               ("les", "les"), ("ila", "i la"), ("i", "i")]


def _separar_particula(palabra: str) -> str:
    for pegada, separada in _PARTICULAS:
        if palabra.endswith(pegada) and len(palabra) - len(pegada) >= 3 and palabra[-len(pegada) - 1].islower():
            return f"{_separar_particula(palabra[:-len(pegada)])} {separada}"
    return palabra


# Palabras que acaban en "de" sin ser la partícula
_NO_PARTICULA = {"alcalde", "conde", "verde", "grande"}


def limpiar_direccion(adreca: str) -> str:
    """Reconstruye la dirección para que el scraper la encuentre:
    "AvRasosdePeguera,67baixos1" -> "Av Rasos de Peguera, 67 baixos 1"."""
    texto = separar_palabras(adreca)
    texto = re.sub(r"\s*,\s*", ", ", texto)                       # espacio tras la coma
    texto = re.sub(r"(?<=[^\W\d_])(?=\d)", " ", texto)             # "Martí19" -> "Martí 19"
    texto = re.sub(r"(?<=\d)(?=[^\W\d_]{2,})", " ", texto)         # "67baixos" -> "67 baixos"
    palabras = []
    trozos = texto.split(" ")
    for i, p in enumerate(trozos):
        if p.isalpha() and p.lower() not in _NO_PARTICULA:
            for pegada, separada in (("dels", "dels"), ("dela", "de la"), ("del", "del"), ("de", "de")):
                if p.endswith(pegada) and len(p) - len(pegada) >= 3 and p[-len(pegada) - 1].islower():
                    p = f"{p[:-len(pegada)]} {separada}"
                    break
            else:
                # "i" de los nombres compuestos ("Costai Cuxart" -> "Costa i Cuxart"): solo si
                # detrás viene otro nombre en mayúscula, para no partir palabras que acaban en "i"
                siguiente = trozos[i + 1] if i + 1 < len(trozos) else ""
                if p.endswith("i") and len(p) >= 4 and p[-2] in "aeo" and siguiente[:1].isupper():
                    p = f"{p[:-1]} i"
        palabras.append(p)
    return " ".join(palabras).strip()


def nombre_municipio(municipi: str) -> str:
    """Reconstruye el nombre del municipio: separa palabras y partículas y recoloca el artículo.
    "HospitaletdeLlobregat(L')" -> "L'Hospitalet de Llobregat"."""
    texto = re.sub(r"(?<=[a-zà-ÿ])d'", " d'", separar_palabras(municipi))   # "Bisbald'Empordà"
    palabras = texto.split()
    palabras = [_separar_particula(p) for p in palabras[:-1]] + palabras[-1:]
    return articulo_delante(" ".join(palabras))
