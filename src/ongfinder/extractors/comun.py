"""Cosas que comparten los tres extractores."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[3] / "data"
SALIDA = DATA / "extraidos"

# Campos de cada registro del esquema global (lo que espera la BD)
CAMPOS = ["nombre", "ambito", "direccion", "codigo_postal", "longitud", "latitud",
          "descripcion", "contacto", "url", "localidad", "provincia"]


def guardar_json(datos, nombre_fichero: str) -> None:
    """Guarda una lista de diccionarios en data/extraidos/<nombre_fichero>."""
    SALIDA.mkdir(parents=True, exist_ok=True)
    with open(SALIDA / nombre_fichero, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)
