from pathlib import Path

from ongfinder.extractors import canarias_extractor, catalunya_extractor, cv_extractor
from ongfinder.extractors.common import AMBITOS, CAMPOS

DATA = Path(__file__).resolve().parents[1] / "data"


def _validos(records):
    assert records
    for r in records:
        assert tuple(r) == CAMPOS
        assert r["nombre"] and r["ambito"] in AMBITOS


def test_utm30_a_wgs84():
    lat, lon = cv_extractor.utm30_a_wgs84(698055, 4211247)  # Los Montesinos
    assert abs(lat - 38.027) < 0.01 and abs(lon + 0.743) < 0.01


def test_cv():
    res = cv_extractor.extract(DATA / "entidades_CV.csv")
    _validos(res.records)
    assert all(r["latitud"] and 37 < r["latitud"] < 41 for r in res.records)
    assert res.records[0]["contacto"] == "966721087//zero@gva.es"


def test_canarias():
    res = canarias_extractor.extract(DATA / "datos-abiertos-csv-segundo-trimestre26.json")
    _validos(res.records)
    assert res.records[0]["direccion"] == "Calle Lomo La Plana 28"  # "_U" no se concatena
    assert res.rejected  # áreas "Varios/Otros" sin ámbito en la plantilla


def test_catalunya():
    res = catalunya_extractor.extract(DATA / "Entitats_ONGD_pretty.xml")
    _validos(res.records)
    assert len(res.records) >= 760
    assert all(r["ambito"] in AMBITOS for r in res.records)
    assert all(r["provincia"] in ("Barcelona", "Girona", "Lleida", "Tarragona", "Madrid") for r in res.records)


def _rec(**kw):
    from ongfinder.extractors.common import make_record
    base = dict(nombre="Ayuda", ambito="MAYORES", localidad="Valencia", provincia="Valencia")
    return make_record(**{**base, **kw})


def _depurar(*recs):
    from ongfinder.extractors.common import Extraction
    from ongfinder.extractors.validation import depurar
    out = Extraction(fuente="T")
    for i, r in enumerate(recs, 1):
        out.total += 1
        out.add(i, r)
    return depurar(out)


def test_rechazos_faltantes_y_duplicados():
    out = _depurar(_rec(), _rec(), _rec(ambito="MUJER"), _rec(nombre=""), _rec(localidad=" "))
    assert [r["ambito"] for r in out.records] == ["MAYORES", "MUJER"]  # otro ámbito no es duplicado
    assert sorted(r["motivo"] for r in out.rejected) == \
        ["duplicado", "valor faltante: localidad", "valor faltante: nombre"]


def test_reparaciones():
    out = _depurar(_rec(nombre="  Ayuda   mutua ", url="www.ayuda.org", contacto="123//mal@",
                        latitud=-0.7, longitud=38.0, codigo_postal="8172", provincia="Barcelona"))
    r = out.records[0]
    assert r["nombre"] == "Ayuda mutua" and r["url"] == "http://www.ayuda.org"
    assert r["contacto"] == ""  # teléfono y email inválidos eliminados
    assert (r["latitud"], r["longitud"]) == (38.0, -0.7)  # intercambiadas
    assert r["codigo_postal"] == "08172"
    assert len({x["fila"] for x in out.repaired}) == 1 and len(out.repaired) >= 5


def test_codigo_postal_incoherente_con_provincia():
    out = _depurar(_rec(codigo_postal="46001", provincia="Barcelona"))
    assert out.records[0]["codigo_postal"] == ""
    assert "incoherente" in out.repaired[0]["motivo"]


def test_coordenadas_fuera_de_rango():
    out = _depurar(_rec(latitud=0.0, longitud=0.0))
    assert out.records[0]["latitud"] is None
