from dataclasses import dataclass


@dataclass
class Ong:
    nombre: str
    ambito: str
    descripcion: str = ""
    direccion: str = ""
    municipio: str = ""
    provincia: str = ""
    codigo_postal: str = ""
    lat: float | None = None
    lon: float | None = None
    web: str = ""
    fuente: str = ""
    contacto: str = ""
    id: int | None = None
    distancia_km: float | None = None

