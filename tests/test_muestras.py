import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path

from ongfinder import config
from ongfinder.extractors import canarias_extractor, catalunya_extractor, cv_extractor
from ongfinder.extractors.fuentes import (
    FUENTES,
    MODO_COMPLETAS,
    MODO_EJEMPLOS,
    MODO_MUESTRAS,
    get_modo,
    set_modo,
)


def test_muestras_archivos_existen():
    muestras = config.MUESTRAS_DIR
    assert (muestras / "entidades_CV.csv").exists()
    assert (muestras / "datos-abiertos-csv-segundo-trimestre26.json").exists()
    assert (muestras / "Entitats_ONGD_pretty.xml").exists()


def test_muestras_exactamente_cinco_registros():
    muestras = config.MUESTRAS_DIR

    # 1. CV CSV: 1 cabecera + 5 filas de datos
    with open(muestras / "entidades_CV.csv", encoding="utf-8-sig") as f:
        reader = list(csv.DictReader(f))
        assert len(reader) == 5

    # 2. Canarias JSON: lista de 5 objetos
    with open(muestras / "datos-abiertos-csv-segundo-trimestre26.json", encoding="utf-8") as f:
        data = json.load(f)
        assert isinstance(data, list)
        assert len(data) == 5

    # 3. Catalunya XML: 5 etiquetas <entitat>
    tree = ET.parse(muestras / "Entitats_ONGD_pretty.xml")
    root = tree.getroot()
    assert len(root.findall("entitat")) == 5


def test_extractores_en_muestras():
    muestras = config.MUESTRAS_DIR

    res_cv = cv_extractor.extract(muestras / "entidades_CV.csv")
    assert res_cv.total == 5
    assert len(res_cv.records) + len(res_cv.rejected) == 5

    res_canarias = canarias_extractor.extract(muestras / "datos-abiertos-csv-segundo-trimestre26.json")
    assert res_canarias.total == 5
    assert len(res_canarias.records) + len(res_canarias.rejected) == 5

    res_cat = catalunya_extractor.extract(muestras / "Entitats_ONGD_pretty.xml")
    assert res_cat.total == 5
    assert len(res_cat.records) + len(res_cat.rejected) == 5


def test_modo_dataset_switching():
    # Comprobar modo por defecto
    set_modo(MODO_MUESTRAS)
    assert get_modo() == MODO_MUESTRAS
    assert all("muestras" in str(p) for _, p in FUENTES.values())

    # Cambiar a completas
    set_modo(MODO_COMPLETAS)
    assert get_modo() == MODO_COMPLETAS
    assert all("muestras" not in str(p) and "ejemplos" not in str(p) for _, p in FUENTES.values())

    # Cambiar a ejemplos
    set_modo(MODO_EJEMPLOS)
    assert get_modo() == MODO_EJEMPLOS
    assert all("ejemplos" in str(p) for _, p in FUENTES.values())

    # Volver a muestras
    set_modo(MODO_MUESTRAS)
    assert get_modo() == MODO_MUESTRAS

