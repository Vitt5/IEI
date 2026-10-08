from ongfinder.config import DATA_DIR
from ongfinder.loaders.base import load_file


def test_formatos_cargan_ongs():
    for f in ("ongs.csv", "ongs.json", "ongs.xml"):
        ongs = load_file(DATA_DIR / f)
        assert ongs and all(o.nombre and o.ambito and o.lat is not None for o in ongs)
