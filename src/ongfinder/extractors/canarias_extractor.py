"""Extractor Canarias (JSON). Mapping: plantillaMappings_Canarias."""
import json
from pathlib import Path

from ongfinder.extractors.common import Extraction, clean, make_record
from ongfinder.extractors.validation import depurar

# area_nombre -> E.ambito
AREA_A_AMBITO = {
    "Tercera Edad": "MAYORES",
    "Discapacidad": "DISCAPACIDAD",
    "Menores Y Juventud": "INFANCIA_Y_JUVENTUD",
    "Mujer": "MUJER",
    "Exclusión Social": "INCLUSION_SOCIAL",
    "Centros Ocupacionales": "EMPLEO_E_INSERCION_LABORAL",
    "Voluntariado": "VOLUNTARIADO_Y_PARTICIPACION_COMUNITARIA",
}
# subarea_nombre -> E.ambito (solo se consulta si area_nombre == "Varios")
SUBAREA_A_AMBITO = {
    "Migración": "MIGRACION",
    "Asociaciones De Trabajadores Empresarios Sindicatos Colegios Profesionales Universidades":
        "EDUCACION_Y_FORMACION",
    "Asociaciones De Enfermos Ongs Relacionadas Con El Área SociO-Sanitaria Organizaciones "
    "Relacionadas Con Autoayuda Terapias Y Salud": "SALUD_Y_ATENCION_SOCIOSANITARIA",
    "Asociaciones Culturales Deportivas SociO-Educativas SociO-Culturales":
        "CULTURA_Y_DESARROLLO_COMUNITARIO",
}


def _ambito(row: dict) -> str | None:
    area = clean(row.get("area_nombre"))
    if area == "Varios":
        return SUBAREA_A_AMBITO.get(clean(row.get("subarea_nombre")))
    return AREA_A_AMBITO.get(area)


def _direccion(row: dict) -> str:
    partes = (row.get(k) for k in ("direccion_tipo_via", "direccion_nombre_via",
                                   "direccion_numero", "direccion_complemento"))
    return " ".join(p for p in map(clean, partes) if p)


def extract(path: str | Path) -> Extraction:
    out = Extraction(fuente="CANARIAS")
    with open(path, encoding="utf-8") as f:
        rows = json.load(f)
    for fila, row in enumerate(rows, 1):
        out.total += 1
        nombre = clean(row.get("denominacion"))
        ambito = _ambito(row)
        if not nombre or not ambito:
            if not nombre:
                out.reject(fila, "valor faltante: nombre", row)
            else:
                out.reject(fila, "área sin ámbito en el mapping", row,
                           f"{row.get('area_nombre')!r} / {row.get('subarea_nombre')!r}")
            continue
        out.add(fila, make_record(
            nombre=nombre, ambito=ambito, direccion=_direccion(row),
            # codigo_postal, longitud, latitud: los rellena el bot a partir de la dirección
            contacto=clean(row.get("telefono_1")), url=clean(row.get("pagina_web")),
            localidad=clean(row.get("direccion_municipio_nombre")),
            provincia=clean(row.get("direccion_provincia_nombre")), fuente="CANARIAS",
        ))
    return depurar(out)
