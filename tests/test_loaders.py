from ongfinder.config import DATA_DIR
from ongfinder.loaders.base import load_file, normalize, normalize_ambito
from ongfinder.models import AMBITOS


def test_formatos_cargan_entidades():
    for f in ("ongs.csv", "ongs.json", "ongs.xml"):
        entidades = load_file(DATA_DIR / f)
        assert entidades and all(e.nombre and e.ambito in AMBITOS and e.latitud is not None for e in entidades)


def test_alias_tipo_y_codigo_postal():
    e = normalize({"nombre": "X", "tipo": "Social", "cp": "3001", "localidad": "Alicante"})
    assert e.ambito == "INCLUSION_SOCIAL" and e.codigo_postal == "03001"
    assert e.localidad.provincia.codigo == "03"  # sale del código postal


def test_provincia_por_nombre():
    e = normalize({"nombre": "X", "ambito": "Mujer", "municipio": "Elche", "provincia": "Alacant"})
    assert e.localidad.codigo == "03-elche" and e.localidad.provincia.nombre == "Alicante/Alacant"


def test_ambitos():
    assert normalize_ambito("SALUD_MENTAL") == "SALUD_MENTAL"
    assert normalize_ambito("Educación y formación") == "EDUCACION_Y_FORMACION"
    assert normalize_ambito("Salud mental") == "SALUD_MENTAL"
    assert normalize_ambito("Salud") == "SALUD_Y_ATENCION_SOCIOSANITARIA"
    assert normalize_ambito("Medioambiente") is None


def test_descarta_sin_ambito_o_sin_provincia():
    assert normalize({"nombre": "X", "ambito": "Medioambiente", "localidad": "Madrid", "provincia": "Madrid"}) is None
    assert normalize({"nombre": "X", "ambito": "Mujer", "localidad": "Madrid"}) is None


def test_codigo_estable():
    raw = {"nombre": "Cruz Roja", "ambito": "Social", "localidad": "Valencia", "provincia": "Valencia"}
    assert normalize(raw).cod_entidad == normalize({**raw, "provincia": "València"}).cod_entidad
