"""Modelos de entrada/salida de las API (esquema global: Entidad + Localidad + Provincia)."""
from typing import Literal

from pydantic import BaseModel, Field

Ambito = Literal[
    "MAYORES", "DISCAPACIDAD", "SALUD_MENTAL", "INFANCIA_Y_JUVENTUD", "MUJER", "MIGRACION",
    "INCLUSION_SOCIAL", "EDUCACION_Y_FORMACION", "EMPLEO_E_INSERCION_LABORAL",
    "SALUD_Y_ATENCION_SOCIOSANITARIA", "VOLUNTARIADO_Y_PARTICIPACION_COMUNITARIA",
    "CULTURA_Y_DESARROLLO_COMUNITARIO",
]


class EntidadOut(BaseModel):
    cod_entidad: int
    nombre: str
    ambito: Ambito
    direccion: str = ""
    codigo_postal: str = ""
    longitud: float | None = None
    latitud: float | None = None
    descripcion: str = ""
    contacto: str = ""
    url: str = ""
    localidad: str
    provincia: str


class CargaIn(BaseModel):
    fuentes: list[Literal["cv", "canarias", "catalunya"]] = Field(min_length=1)


class InformeFuente(BaseModel):
    """Informe ETL de una fuente (equivale a Extraction.informe())."""
    fuente: str
    total: int
    cargados: int
    reparados: int
    rechazados: int
    reparaciones_por_motivo: dict[str, int] = {}
    rechazos_por_motivo: dict[str, int] = {}
    detalle_reparados: list[dict] = []
    detalle_rechazados: list[dict] = []


class InformeCarga(BaseModel):
    fuentes: list[InformeFuente]


class BorradoOut(BaseModel):
    borradas: int
