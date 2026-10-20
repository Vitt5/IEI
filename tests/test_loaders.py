from ongfinder.config import DATA_DIR
from ongfinder.loaders.base import load_file


def test_formatos_cargan_ongs():
    for f in ("ongs.csv", "ongs.json", "ongs.xml"):
        ongs = load_file(DATA_DIR / f)
        assert ongs and all(o.nombre and o.ambito and o.lat is not None for o in ongs)


def test_alias_tipo_y_codigo_postal():
    from ongfinder.loaders.base import normalize
    o = normalize({"nombre": "X", "tipo": "Social", "cp": "3001"}, "test")
    assert o.ambito == "Social" and o.codigo_postal == "03001"
