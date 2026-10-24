"""Wrapper Catalunya (origen XML). Arranque: uvicorn ongfinder.wrappers.catalunya_wrapper:app --app-dir src --port 8103"""
import xml.etree.ElementTree as ET
from pathlib import Path

from ongfinder.wrappers.base import crear_wrapper

DATA_DIR = Path(__file__).resolve().parents[3] / "data"


def leer_origen() -> list[dict]:
    path = DATA_DIR / "Entitats_ONGD_pretty.xml"
    tree = ET.parse(path)
    root = tree.getroot()
    records = []
    for el in root.findall(".//entitat") or root:
        if el.tag != "entitat":
            continue
        records.append({c.tag: (c.text or "") for c in el})
    return records


app = crear_wrapper("CATALUNYA", leer_origen)

