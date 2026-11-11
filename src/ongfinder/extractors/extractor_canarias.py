"""Extractor Canarias (fuente JSON)."""
import json

from ongfinder.extractors.comun import DATA

ORIGEN = DATA / "datos-abiertos-csv-segundo-trimestre26.json"

# Primeros 2 dígitos del CP de la comunidad (Las Palmas, Santa Cruz de Tenerife). Un CP que no
# empiece así es de otra comunidad y el registro se descarta en main.py
PREFIJOS_CP = ("35", "38")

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
}

def leer_fuente() -> list[dict]:
    """PASO 1 (wrapper): lee el JSON y lo devuelve como lista de diccionarios."""
    # TODOfile
    file = open(ORIGEN, encoding="utf-8")
    return json.load(file)

#Hacer el Mapping Semántico
def mapear(registro: dict) -> dict | None:
    """PASO 2: convierte un registro del JSON al esquema global. Devuelve None si no vale."""
    nombre = registro.get("denominacion").strip()
    ambito = getAmbito(registro)
    if not ambito: return None
    direccion = getDireccion(registro)
    contacto = limpiar(registro.get("telefono_1").strip())
    url = limpiar(registro.get("pagina_web").strip())
    localidad = limpiar(registro.get("direccion_municipio_nombre").strip())
    provincia = limpiar(registro.get("direccion_provincia_nombre").strip())
    if not nombre or not localidad or not provincia: return None

    # Campos usados que venían como "_U" y limpiar() ha dejado en blanco
    vacios = [c for c in CAMPOS_CON_U if registro.get(c, "").strip() == "_U"]
    reparaciones = [f"valor '_U' convertido a vacío en: {', '.join(vacios)}"] if vacios else []

    return {
        "nombre": nombre,
        "ambito": ambito,
        "direccion": direccion,
        "codigo_postal": "",      # no viene en el JSON
        "longitud": None,
        "latitud": None,
        "descripcion": "",
        "contacto": contacto,
        "url": url,
        "localidad": localidad,
        "provincia": provincia,
        "reparaciones": reparaciones,   # no va a la BD: main.py lo muestra por pantalla
    }

#Obtener la direccion única
def getDireccion(registro: dict):
    tipo_via = limpiar(registro.get("direccion_tipo_via").strip())
    nombre_via = limpiar(registro.get("direccion_nombre_via").strip())
    direccion_numero = limpiar(registro.get("direccion_numero").strip())
    direccion_complemento = limpiar(registro.get("direccion_complemento").strip())

    # Solo se unen las partes que tienen valor, para no dejar comas o espacios sueltos
    via = " ".join(p for p in [tipo_via, nombre_via] if p)
    direccion = ", ".join(p for p in [via, direccion_numero, direccion_complemento] if p)
    return direccion

#Obtener el ámbito
def getAmbito(registro: dict):
    area = limpiar(registro.get("area_nombre").strip())
    if area == "": return None
    elif area != "Varios" and area != "Varios": return AREA_A_AMBITO.get(area)
    else: 
        subarea = limpiar(registro.get("subarea_nombre").strip())
        return SUBAREA_A_AMBITO.get(subarea)
        


#Limpiar cuando el campo es vacio "_U"
def limpiar(campo: str):
    if campo == "_U" or not campo:
        return ""
    return campo