"""Wrapper CV (origen CSV). Arranque: uvicorn ongfinder.wrappers.cv_wrapper:app --app-dir src --port 8101"""
from ongfinder.wrappers.base import crear_wrapper


def leer_origen() -> list[dict]:
    raise NotImplementedError("Pendiente: leer data/entidades_CV.csv como lista de dicts")


app = crear_wrapper("CV", leer_origen)
