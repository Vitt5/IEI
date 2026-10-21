from ongfinder.config import EJEMPLOS_DIR
from ongfinder.loaders.base import load_file, normalize, normalize_ambito
from ongfinder.models import AMBITOS


def test_ejemplos_cargan_completos():
    """Todos los ficheros de data/ejemplos (los que ofrece la UI) cargan todas sus filas."""
    ficheros = sorted(EJEMPLOS_DIR.glob("*.*"))
    assert {f.suffix for f in ficheros} >= {".csv", ".json", ".xml"}
    for f in ficheros:
        entidades = load_file(f)
        assert entidades and all(e.nombre and e.ambito in AMBITOS and e.latitud is not None
                                 and e.localidad.provincia.nombre and e.fuente == f.name for e in entidades)


def test_alias_tipo_y_codigo_postal():
    e = normalize({"nombre": "X", "tipo": "Social", "cp": "3001", "localidad": "Alicante"})
    assert e.ambito == "INCLUSION_SOCIAL" and e.codigo_postal == "03001"
    assert e.localidad.provincia.nombre == "Alicante/Alacant"  # sale del código postal


def test_provincia_por_nombre():
    e = normalize({"nombre": "X", "ambito": "Mujer", "municipio": "Elche", "provincia": "Alacant"})
    assert e.localidad.nombre == "Elche" and e.localidad.provincia.nombre == "Alicante/Alacant"


def test_ambitos():
    assert normalize_ambito("SALUD_MENTAL") == "SALUD_MENTAL"
    assert normalize_ambito("Educación y formación") == "EDUCACION_Y_FORMACION"
    assert normalize_ambito("Salud mental") == "SALUD_MENTAL"
    assert normalize_ambito("Salud") == "SALUD_Y_ATENCION_SOCIOSANITARIA"
    assert normalize_ambito("Medioambiente") is None


def test_descarta_sin_ambito_o_sin_provincia():
    assert normalize({"nombre": "X", "ambito": "Medioambiente", "localidad": "Madrid", "provincia": "Madrid"}) is None
    assert normalize({"nombre": "X", "ambito": "Mujer", "localidad": "Madrid"}) is None


def test_provincia_canonica():
    # Distintas grafías de la misma provincia acaban en la misma fila de la BD
    raw = {"nombre": "Cruz Roja", "ambito": "Social", "localidad": "Valencia", "provincia": "Valencia"}
    assert normalize(raw).localidad == normalize({**raw, "provincia": "València"}).localidad
