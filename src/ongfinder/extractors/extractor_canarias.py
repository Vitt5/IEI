"""Extractor Canarias (fuente JSON, recibida a través del wrapper CAN)."""
import json
from collections import Counter, defaultdict
from functools import lru_cache

import requests

from ongfinder import config
from ongfinder.extractors.comun import DATA, articulo_delante

# Primeros 2 dígitos del CP de la comunidad (Las Palmas, Santa Cruz de Tenerife). Un CP que no
# empiece así es de otra comunidad y el registro se descarta en main.py
PREFIJO_A_PROVINCIA = {
    "35": "Las Palmas",
    "38": "Santa Cruz de Tenerife",
}
PREFIJOS_CP = tuple(PREFIJO_A_PROVINCIA)
PROVINCIAS_CANARIAS = set(PREFIJO_A_PROVINCIA.values())

# Criterios de búsqueda que esta fuente NO trae nunca. Obtenerlos (scraping o IA) es la
# transformación normal de la fuente, no la reparación de un error, así que no se informan como
# reparación (G7). Si falta un dato que la fuente sí suele traer, eso sí se informa.
CAMPOS_QUE_NO_TRAE = ("codigo_postal", "coordenadas")   # el JSON no trae ni CP ni coordenadas

# Isla -> provincia (sirve para reparar la provincia cuando falta o viene mal)
ISLA_A_PROVINCIA = {
    "TF": "Santa Cruz de Tenerife", "LP": "Santa Cruz de Tenerife",
    "GO": "Santa Cruz de Tenerife", "HI": "Santa Cruz de Tenerife",
    "GC": "Las Palmas", "LA": "Las Palmas", "FU": "Las Palmas",
}



def leer_fuente() -> list[dict]:
    """PASO 1: pide al wrapper CAN los datos de la fuente (el JSON tal cual)."""
    url = f"{config.WRAPPER_CAN_URL}/entidades"
    try:
        respuesta = requests.get(url, timeout=60)
    except requests.ConnectionError as e:
        raise RuntimeError(f"No se puede conectar con el wrapper CAN en {url}. "
                           f"¿Está arrancado? (python main.py lo arranca)") from e
    respuesta.raise_for_status()  # 503 del wrapper (JSON no encontrado/ilegible) -> excepción
    return respuesta.json()


# Mapeo de area_nombre al enum oficial de ámbitos
AREA_A_AMBITO = {
    "Tercera Edad": "MAYORES",
    "Discapacidad": "DISCAPACIDAD",
    "Menores Y Juventud": "INFANCIA_Y_JUVENTUD",
    "Mujer": "MUJER",
    "Exclusión Social": "INCLUSION_SOCIAL",
    "Centros Ocupacionales": "EMPLEO_E_INSERCION_LABORAL",
    "Voluntariado": "VOLUNTARIADO_Y_PARTICIPACION_COMUNITARIA",
}

# Subáreas cuando area_nombre == "Varios" (opcional para rescatar más ONGs)
SUBAREA_A_AMBITO = {
    "Migración": "MIGRACION",
    "Asociaciones De Trabajadores Empresarios Sindicatos Colegios Profesionales Universidades":
        "EDUCACION_Y_FORMACION",
    "Asociaciones De Enfermos Ongs Relacionadas Con El Área SociO-Sanitaria Organizaciones "
    "Relacionadas Con Autoayuda Terapias Y Salud": "SALUD_Y_ATENCION_SOCIOSANITARIA",
    "Asociaciones Culturales Deportivas SociO-Educativas SociO-Culturales":
        "CULTURA_Y_DESARROLLO_COMUNITARIO",
    "Comedores Sociales Casas Hogar Comunidades Religiosas Talleres Sociales Desarrollo Social E Inserción Social Y Fomento Y Empleo":
        "INCLUSION_SOCIAL",
}


def limpiar(campo) -> str:
    """Convierte None, cadenas vacías y los valores de relleno ('_U', 'Desconocido/a') en ''.

    Acepta también números (p. ej. un id que llegue como 38 en vez de "38")."""
    texto = "" if campo is None else str(campo).strip()
    if texto in ("_U", "Desconocido", "Desconocida"):
        return ""
    return texto

def getDireccion(registro: dict) -> str:
    """Construye una dirección limpia concatenando únicamente las partes no vacías."""
    tipo_via = limpiar(registro.get("direccion_tipo_via"))
    nombre_via = limpiar(registro.get("direccion_nombre_via"))
    numero = limpiar(registro.get("direccion_numero"))
    complemento = limpiar(registro.get("direccion_complemento"))

    partes = []
    via = f"{tipo_via} {nombre_via}".strip()
    if via:
        partes.append(via)
    if numero:
        partes.append(numero)
    if complemento:
        partes.append(complemento)

    return ", ".join(partes)


def getAmbito(registro: dict) -> str | None:
    """Obtiene el ámbito canónico a partir del área (o de la subárea si el área es 'Varios').

    Devuelve None si no se puede deducir (p. ej. 'Varios' sin subárea): en ese caso el bot de IA
    lo asigna a partir del nombre, igual que en Cataluña. Solo si la IA tampoco puede se rechaza."""
    area = limpiar(registro.get("area_nombre"))
    if area == "Varios":
        return SUBAREA_A_AMBITO.get(limpiar(registro.get("subarea_nombre")))
    return AREA_A_AMBITO.get(area)


def getProvincia(registro: dict) -> tuple[str | None, list[str]]:
    """Decide la provincia con tres pistas: el campo provincia, la isla y el código de municipio.

    Se queda con la que coincide en al menos dos pistas; si no hay mayoría, manda el campo provincia.
    Devuelve (provincia o None, reparaciones/avisos para el informe)."""
    reparaciones = []
    prov_campo = limpiar(registro.get("direccion_provincia_nombre"))
    prov_id = limpiar(registro.get("direccion_provincia_id"))
    if prov_campo not in PROVINCIAS_CANARIAS:
        prov_campo = PREFIJO_A_PROVINCIA.get(prov_id) if prov_id else None
    prov_isla = ISLA_A_PROVINCIA.get(limpiar(registro.get("direccion_isla_id")))
    mun_id = limpiar(registro.get("direccion_municipio_id"))
    prov_mun = PREFIJO_A_PROVINCIA.get(mun_id[:2]) if mun_id else None

    pistas = [p for p in (prov_campo, prov_isla, prov_mun) if p]
    if not pistas:
        return None, reparaciones
    mas_votada, votos = Counter(pistas).most_common(1)[0]
    provincia = mas_votada if votos >= 2 else (prov_campo or pistas[0])

    original = str(registro.get("direccion_provincia_nombre") or "").strip()
    if prov_campo != provincia:
        reparaciones.append(f"provincia '{original}' no válida o incoherente -> {provincia} "
                            f"(deducida de la isla y del código de municipio)")
    if prov_mun and prov_mun != provincia:
        reparaciones.append(f"código de municipio {mun_id} incoherente con la provincia {provincia} "
                            f"(su prefijo es de {prov_mun}): se toma la localidad por su nombre")
    return provincia, reparaciones


# JSON completo de Canarias (el de la Entrega 1). NO se carga en la BD: solo se usa como tabla de
# consulta código de municipio -> nombre, igual que el XML completo en Cataluña.
FICHERO_REFERENCIA = DATA / "datosCompletos" / "datos-abiertos-csv-segundo-trimestre26.json"


@lru_cache(maxsize=1)
def municipio_por_id() -> dict[str, str]:
    """Código de municipio -> nombre, el que más se repite en el JSON completo.
    Ej.: '35001' -> 'Palmas de Gran Canaria (Las)'."""
    votos: dict[str, Counter] = defaultdict(Counter)
    try:
        with open(FICHERO_REFERENCIA, encoding="utf-8") as f:
            for r in json.load(f):
                mun_id = limpiar(r.get("direccion_municipio_id"))
                nombre = limpiar(r.get("direccion_municipio_nombre"))
                if mun_id and nombre:
                    votos[mun_id][nombre] += 1
    except (OSError, ValueError):
        return {}   # sin fichero de referencia solo vale el nombre que traiga el registro
    return {mun_id: c.most_common(1)[0][0] for mun_id, c in votos.items()}


def nombre_municipio(registro: dict) -> tuple[str, str | None]:
    """Devuelve (nombre del municipio, reparación o None).

    Si el nombre viene vacío o como '_U', se saca del código de municipio
    (Asociación de Celíacos: '_U' con código 35001 -> Las Palmas de Gran Canaria)."""
    nombre = limpiar(registro.get("direccion_municipio_nombre"))
    if nombre:
        return nombre, None
    mun_id = limpiar(registro.get("direccion_municipio_id"))
    deducido = municipio_por_id().get(mun_id)
    if deducido:
        original = str(registro.get("direccion_municipio_nombre") or "").strip()
        return deducido, (f"municipio '{original or '(vacío)'}' -> '{articulo_delante(deducido)}' "
                          f"(deducido del código de municipio {mun_id})")
    return "", None


def motivo_descarte_mapeo(registro: dict) -> str | None:
    """Devuelve el motivo por el que un registro no se puede mapear, o None si es válido."""
    if not limpiar(registro.get("denominacion")):
        return "sin nombre / denominación vacía"
    if not nombre_municipio(registro)[0]:
        return "sin localidad / municipio (ni nombre ni código de municipio conocido)"
    prov_campo = limpiar(registro.get("direccion_provincia_nombre"))
    prov_id = limpiar(registro.get("direccion_provincia_id"))
    if prov_campo and prov_id not in PREFIJO_A_PROVINCIA and prov_campo not in PROVINCIAS_CANARIAS:
        return f"provincia de fuera de Canarias ({prov_campo})"
    if getProvincia(registro)[0] is None:
        return "sin provincia (ni en el campo provincia, ni en la isla, ni en el código de municipio)"
    return None   # el ámbito que falte lo pone la IA; si no puede, se rechaza después ("sin ámbito")


def mapear(registro: dict) -> dict | None:
    """PASO 2: convierte un registro del JSON al esquema global. Devuelve None si no vale."""
    if motivo_descarte_mapeo(registro) is not None:
        return None

    nombre = limpiar(registro.get("denominacion"))
    provincia, reparaciones = getProvincia(registro)

    # Localidad: si el nombre falta ('_U') se saca del código de municipio
    nombre_mun, reparacion = nombre_municipio(registro)
    if reparacion:
        reparaciones.append(reparacion)
    # Artículo delante. 'Palmas de Gran Canaria (Las)' es el formato normal de la fuente y no se
    # informa (G7); 'Oliva La' (sin paréntesis) sí, porque es un nombre mal formado
    localidad = articulo_delante(nombre_mun)
    if localidad != nombre_mun and "(" not in nombre_mun:
        reparaciones.append(f"localidad '{nombre_mun}' con el artículo detrás -> '{localidad}'")

    # Los '_U' de dirección, teléfono o web se dejan vacíos sin informarlo: no son criterios de
    # búsqueda (R4). Los de provincia y municipio ya se informan arriba, con el valor que los repara

    return {
        "nombre": nombre,
        "ambito": getAmbito(registro),   # None -> lo asigna el bot de IA
        "direccion": getDireccion(registro),
        "codigo_postal": "",  # Canarias no incluye CP en origen
        "longitud": None,     # Canarias no incluye coordenadas en origen
        "latitud": None,
        "descripcion": "",
        "contacto": limpiar(registro.get("telefono_1")),
        "url": limpiar(registro.get("pagina_web")),
        "localidad": localidad,
        "provincia": provincia,
        "reparaciones": reparaciones,   # no va a la BD: main.py lo muestra por pantalla
    }
