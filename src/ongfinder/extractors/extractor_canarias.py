"""Extractor Canarias (fuente JSON)."""
import json

from ongfinder.extractors.comun import DATA

ORIGEN = DATA / "datos-abiertos-csv-segundo-trimestre26.json"

# Primeros 2 dígitos del CP de la comunidad (Las Palmas, Santa Cruz de Tenerife). Un CP que no
# empiece así es de otra comunidad y el registro se descarta en main.py
PREFIJO_A_PROVINCIA = {
    "35": "Las Palmas",
    "38": "Santa Cruz de Tenerife",
}
PREFIJOS_CP = tuple(PREFIJO_A_PROVINCIA)  



# Campos que usa mapear() y pueden venir como "_U" (vacío). Se usan para informar de la reparación
CAMPOS_CON_U = ["direccion_tipo_via", "direccion_nombre_via", "direccion_numero",
                "direccion_complemento", "telefono_1", "pagina_web",
                "direccion_municipio_nombre", "direccion_provincia_nombre"]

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


def limpiar(campo: str | None) -> str:
    """Convierte None, cadenas vacías y el valor centinela '_U' de Canarias en ''. Ademas para la demo tambien rechaza 'Desconocido'."""
    if not campo or campo.strip() in ("_U", "Desconocido", "Desconocida"):
        return ""
    return campo.strip()


def leer_fuente() -> list[dict]:
    """PASO 1 (wrapper): lee el JSON y lo devuelve como lista de diccionarios."""
    with open(ORIGEN, encoding="utf-8") as f:
        return json.load(f)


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
    """Obtiene el ámbito canónico según el enum oficial a partir de area o subárea."""
    area = limpiar(registro.get("area_nombre"))
    if not area:
        return None

    if area == "Varios":
        subarea = limpiar(registro.get("subarea_nombre"))
        return SUBAREA_A_AMBITO.get(subarea)

    return AREA_A_AMBITO.get(area)


def motivo_descarte_mapeo(registro: dict) -> str | None:
    """Devuelve el motivo por el que un registro no se puede mapear, o None si es válido."""
    nombre = limpiar(registro.get("denominacion"))
    if not nombre:
        return "sin nombre / denominación vacía"
    localidad = limpiar(registro.get("direccion_municipio_nombre"))
    if not localidad:
        return "sin localidad / municipio"
    provincia = limpiar(registro.get("direccion_provincia_nombre"))
    if not provincia:
        return "sin provincia"

    area = limpiar(registro.get("area_nombre"))
    if not area:
        return "sin área / ámbito"
    if area == "Varios":
        subarea = limpiar(registro.get("subarea_nombre"))
        if not subarea:
            return "sin subámbito (subárea no especificada)"
        if subarea not in SUBAREA_A_AMBITO:
            return f"subámbito no contemplado ({subarea})"
    elif area not in AREA_A_AMBITO:
        return f"ámbito no contemplado ({area})"

    return None


def mapear(registro: dict) -> dict | None:
    """PASO 2: convierte un registro del JSON al esquema global. Devuelve None si no vale."""
    nombre = limpiar(registro.get("denominacion"))
    localidad = limpiar(registro.get("direccion_municipio_nombre"))
    provincia = limpiar(registro.get("direccion_provincia_nombre"))
    ambito = getAmbito(registro)

    # La BD exige obligatoriamente nombre, localidad, provincia y ámbito válido. Si algun campo no tiene valor, no se meterá a la BD
    if not nombre or not localidad or not provincia or ambito is None:
        return None

    # Campos usados que venían como "_U" y limpiar() ha dejado en blanco
    vacios = [c for c in CAMPOS_CON_U if (registro.get(c) or "").strip() == "_U"]
    reparaciones = [f"valor '_U' convertido a vacío en: {', '.join(vacios)}"] if vacios else []

    return {
        "nombre": nombre,
        "ambito": ambito,
        "direccion": getDireccion(registro),
        "codigo_postal": "",  # Canarias no incluye CP en origen
        "longitud": None,     # Canarias no incluye coordenadas en origen
        "latitud": None,      # Canarias no incluye coordenadas en origen
        "descripcion": "",
        "contacto": limpiar(registro.get("telefono_1")),
        "url": limpiar(registro.get("pagina_web")),
        "localidad": localidad,
        "provincia": provincia,
        "reparaciones": reparaciones,   # no va a la BD: main.py lo muestra por pantalla
    }
