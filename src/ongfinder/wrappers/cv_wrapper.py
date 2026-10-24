"""Wrapper CV (origen CSV). Arranque: uvicorn ongfinder.wrappers.cv_wrapper:app --app-dir src --port 8101"""
import csv
from pathlib import Path

from ongfinder.wrappers.base import crear_wrapper

DATA_DIR = Path(__file__).resolve().parents[3] / "data"


def leer_origen() -> list[dict]:
    path = DATA_DIR / "entidades_CV.csv"
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


app = crear_wrapper("CV", leer_origen)
