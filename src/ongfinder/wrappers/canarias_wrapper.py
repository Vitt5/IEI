"""Wrapper Canarias (origen JSON). Arranque: uvicorn ongfinder.wrappers.canarias_wrapper:app --app-dir src --port 8102"""
import json
from pathlib import Path

from ongfinder.wrappers.base import crear_wrapper

DATA_DIR = Path(__file__).resolve().parents[3] / "data"


def leer_origen() -> list[dict]:
    path = DATA_DIR / "datos-abiertos-csv-segundo-trimestre26.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


app = crear_wrapper("CANARIAS", leer_origen)
