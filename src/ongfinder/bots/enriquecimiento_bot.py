"""Bot (Selenium) que completa los datos que faltan en las fuentes.

Requiere: pip install selenium
- CV: código postal a partir de las coordenadas.
- Canarias: código postal, latitud y longitud a partir de la dirección.
"""


def codigo_postal_desde_coordenadas(lat: float, lon: float) -> str:
    raise NotImplementedError("Pendiente")


def coordenadas_desde_direccion(direccion: str, localidad: str, provincia: str) -> tuple[float, float] | None:
    raise NotImplementedError("Pendiente")


def enriquecer(registros: list[dict]) -> list[dict]:
    """Rellena codigo_postal / latitud / longitud vacíos de registros del esquema global.
    Debe ejecutarse antes de validation.depurar() para que se compruebe la coherencia del CP."""
    raise NotImplementedError("Pendiente")
