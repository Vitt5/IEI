"""Wrapper Canarias (origen JSON). Arranque: uvicorn ongfinder.wrappers.canarias_wrapper:app --app-dir src --port 8102"""
from ongfinder.wrappers.base import crear_wrapper


def leer_origen() -> list[dict]:
    raise NotImplementedError("Pendiente: leer el JSON de Canarias de data/")


app = crear_wrapper("CANARIAS", leer_origen)
