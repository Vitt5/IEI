import xml.etree.ElementTree as ET
from pathlib import Path

from ongfinder.config import DATA_DIR
from ongfinder.wrappers.ambitos import AMBITOS_OFICIALES
from ongfinder.wrappers.canarias import CanariasWrapper
from ongfinder.wrappers.catalunya import CatalunyaWrapper
from ongfinder.wrappers.provincias import PROVINCIAS_POR_PREFIJO, provincia_desde_cp


def test_provincias_desde_cp():
    assert provincia_desde_cp("08001") == "Barcelona"
    assert provincia_desde_cp("17001") == "Girona"
    assert provincia_desde_cp("25001") == "Lleida"
    assert provincia_desde_cp("43001") == "Tarragona"
    assert provincia_desde_cp("35001") == "Las Palmas"
    assert provincia_desde_cp("46001") == "Valencia"
    assert provincia_desde_cp("28001") == "Madrid"
    assert provincia_desde_cp("") == ""


def test_canarias_mapping_reglas():
    wrapper = CanariasWrapper()

    # Mapeos directos de area_nombre
    assert wrapper.map_ambito("Tercera Edad", "") == "Mayores"
    assert wrapper.map_ambito("Discapacidad", "") == "Discapacidad"
    assert wrapper.map_ambito("Menores Y Juventud", "") == "Infancia_Y_Juventud"
    assert wrapper.map_ambito("Menores Y Joventud", "") == "Infancia_Y_Juventud"
    assert wrapper.map_ambito("Mujer", "") == "Mujer"
    assert wrapper.map_ambito("Exclusión Social", "") == "Inclusion_Social"
    assert wrapper.map_ambito("Centros Ocupacionales", "") == "Empleo_E_Insercion_Laboral"
    assert wrapper.map_ambito("Voluntariado", "") == "Voluntariado_Y_Participacion_Comunitaria"

    # Mapeos cuando area es Varios según subarea_nombre
    assert wrapper.map_ambito("Varios", "Migración") == "Migracion"
    assert wrapper.map_ambito("Varios", "Asociaciones De Trabajadores Empresarios Sindicatos Colegios Profesionales Universidades") == "Educacion_Y_Formacion"
    assert wrapper.map_ambito("Varios", "Asociaciones De Enfermos Ongs Relacionadas Con El Área SociO-Sanitaria Organizaciones Relacionadas Con Autoayuda Terapias Y Salud") == "Salud_Y_Atencion_Sociosanitaria"
    assert wrapper.map_ambito("Varios", "Asociaciones Culturales Deportivas SociO-Educativas SociO-Culturales") == "Cultura_Y_Desarrollo_Comunitario"


def test_canarias_transformar_item():
    wrapper = CanariasWrapper()
    item = {
        "denominacion": "Asociación Prueba Canarias",
        "area_nombre": "Tercera Edad",
        "subarea_nombre": "_U",
        "direccion_tipo_via": "Calle",
        "direccion_nombre_via": "Mayor",
        "direccion_numero": "10",
        "direccion_complemento": "_U",
        "telefono_1": "928123456",
        "pagina_web": "www.pruebacanarias.org",
        "direccion_municipio_nombre": "Las Palmas de Gran Canaria",
        "direccion_provincia_nombre": "Las Palmas",
    }
    ong = wrapper.transformar_item(item)
    assert ong is not None
    assert ong.nombre == "Asociación Prueba Canarias"
    assert ong.ambito == "Mayores"
    assert ong.direccion == "Calle Mayor, 10"
    assert ong.contacto == "928123456"
    assert ong.web == "https://www.pruebacanarias.org"
    assert ong.municipio == "Las Palmas de Gran Canaria"
    assert ong.provincia == "Las Palmas"
    assert ong.lat is None
    assert ong.lon is None


def test_catalunya_transformar_item():
    wrapper = CatalunyaWrapper()

    xml_str = """
    <entitat>
        <nom_de_l_entitat>Associacio de Suport a la Infancia</nom_de_l_entitat>
        <adre_a>Carrer de la Pau, 5</adre_a>
        <codi_postal>08001</codi_postal>
        <municipi>Barcelona</municipi>
        <tel_fon>933000000</tel_fon>
        <web>www.infanciabcn.cat</web>
    </entitat>
    """
    elem = ET.fromstring(xml_str)
    ong = wrapper.transformar_entidad(elem)
    assert ong is not None
    assert ong.nombre == "Associacio de Suport a la Infancia"
    assert ong.ambito == "Infancia_Y_Juventud"
    assert ong.direccion == "Carrer de la Pau, 5"
    assert ong.codigo_postal == "08001"
    assert ong.provincia == "Barcelona"
    assert ong.municipio == "Barcelona"
    assert ong.contacto == "933000000"
    assert ong.web == "https://www.infanciabcn.cat"


def test_cargar_dataset_real_canarias():
    f = DATA_DIR / "datos-abiertos-csv-segundo-trimestre26.json"
    if f.exists():
        wrapper = CanariasWrapper()
        ongs = wrapper.load(f)
        assert len(ongs) == 810
        assert all(o.nombre for o in ongs)
        assert all(o.ambito in AMBITOS_OFICIALES for o in ongs)
        assert sum(bool(o.provincia) for o in ongs) >= 800


def test_cargar_dataset_real_catalunya():
    f = DATA_DIR / "Entitats_ONGD_pretty.xml"
    if f.exists():
        wrapper = CatalunyaWrapper()
        ongs = wrapper.load(f)
        assert len(ongs) == 765
        assert all(o.nombre for o in ongs)
        assert all(o.ambito in AMBITOS_OFICIALES for o in ongs)
        assert all(o.provincia in PROVINCIAS_POR_PREFIJO.values() or o.provincia == "" for o in ongs)

