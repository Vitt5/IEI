from dataclasses import dataclass

# Valores del enum ambito_enum de la BD -> texto que se muestra en la interfaz
AMBITOS = {
    "MAYORES": "Mayores",
    "DISCAPACIDAD": "Discapacidad",
    "SALUD_MENTAL": "Salud mental",
    "INFANCIA_Y_JUVENTUD": "Infancia y juventud",
    "MUJER": "Mujer",
    "MIGRACION": "Migración",
    "INCLUSION_SOCIAL": "Inclusión social",
    "EDUCACION_Y_FORMACION": "Educación y formación",
    "EMPLEO_E_INSERCION_LABORAL": "Empleo e inserción laboral",
    "SALUD_Y_ATENCION_SOCIOSANITARIA": "Salud y atención sociosanitaria",
    "VOLUNTARIADO_Y_PARTICIPACION_COMUNITARIA": "Voluntariado y participación comunitaria",
    "CULTURA_Y_DESARROLLO_COMUNITARIO": "Cultura y desarrollo comunitario",
}


@dataclass
class Provincia:
    codigo: str
    nombre: str


@dataclass
class Localidad:
    codigo: str
    nombre: str
    provincia: Provincia


@dataclass
class Entidad:
    cod_entidad: str
    nombre: str
    ambito: str
    localidad: Localidad
    direccion: str = ""
    codigo_postal: str = ""
    longitud: float | None = None
    latitud: float | None = None
    descripcion: str = ""
    contacto: str = ""
    url: str = ""
    distancia_km: float | None = None
