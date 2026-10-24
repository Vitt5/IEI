"""Extractor Catalunya (XML). Mapping: plantillaMappings_CAT."""
import os
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from ongfinder.extractors.common import Extraction, clean, make_record
from ongfinder.extractors.validation import depurar
from ongfinder.loaders.provincias import PROVINCIAS


def _sin_tildes(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


def _clasificar_ambito(nombre: str) -> str:
    """Clasifica el nombre de la ONGD en uno de los 12 ámbitos oficiales del enum.
    
    Usa la API de Gemini (con el campo NOM DE L'ENTITAT) si está configurada GEMINI_API_KEY,
    o heurística basada en palabras clave en catalán y castellano como fallback inmediato.
    """
    api_key = os.getenv("GEMINI_API_KEY", "")
    if api_key:
        try:
            import requests
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
            prompt = (
                f"Clasifica la ONG \"{nombre}\" en exactamente uno de estos ámbitos: "
                "MAYORES, DISCAPACIDAD, SALUD_MENTAL, INFANCIA_Y_JUVENTUD, MUJER, MIGRACION, "
                "INCLUSION_SOCIAL, EDUCACION_Y_FORMACION, EMPLEO_E_INSERCION_LABORAL, "
                "SALUD_Y_ATENCION_SOCIOSANITARIA, VOLUNTARIADO_Y_PARTICIPACION_COMUNITARIA, "
                "CULTURA_Y_DESARROLLO_COMUNITARIO. Responde solo el valor en mayúsculas."
            )
            resp = requests.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.0}},
                timeout=3,
            )
            if resp.status_code == 200:
                res = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip().upper()
                for ambito in ("MAYORES", "DISCAPACIDAD", "SALUD_MENTAL", "INFANCIA_Y_JUVENTUD", "MUJER",
                               "MIGRACION", "INCLUSION_SOCIAL", "EDUCACION_Y_FORMACION",
                               "EMPLEO_E_INSERCION_LABORAL", "SALUD_Y_ATENCION_SOCIOSANITARIA",
                               "VOLUNTARIADO_Y_PARTICIPACION_COMUNITARIA", "CULTURA_Y_DESARROLLO_COMUNITARIO"):
                    if ambito in res:
                        return ambito
        except Exception:
            pass

    # Heurística de fallback en catalán y castellano
    n = _sin_tildes(nombre)
    if any(k in n for k in ("salut mental", "salud mental", "psiquiatr", "psicol")):
        return "SALUD_MENTAL"
    if any(k in n for k in ("gent gran", "avis", "tercera edad", "mayores", "ancian", "geriatri")):
        return "MAYORES"
    if any(k in n for k in ("discapacit", "minusval", "sord", "cec", "cieg", "paralisi", "autism", "down")):
        return "DISCAPACIDAD"
    if any(k in n for k in ("infan", "jov", "nen", "menor", "lleure", "puericult", "pediatric")):
        return "INFANCIA_Y_JUVENTUD"
    if any(k in n for k in ("dona", "dones", "mujer", "mujeres", "femen", "matern")):
        return "MUJER"
    if any(k in n for k in ("refugi", "migra", "asil", "acollida", "inmigra", "sahara", "palestin", "saharaui")):
        return "MIGRACION"
    if any(k in n for k in ("laboral", "treball", "empleo", "insercio", "ocupacio", "sindica")):
        return "EMPLEO_E_INSERCION_LABORAL"
    if any(k in n for k in ("salut", "salud", "metg", "medic", "farmac", "sanitar", "oncolog", "cancer", "malalt", "sida", "hospital")):
        return "SALUD_Y_ATENCION_SOCIOSANITARIA"
    if any(k in n for k in ("educa", "formaci", "ensenyament", "alfabetitz", "escola", "universit")):
        return "EDUCACION_Y_FORMACION"
    if any(k in n for k in ("cultur", "art", "music", "teatre", "patrimoni", "medi ambient", "ecolog")):
        return "CULTURA_Y_DESARROLLO_COMUNITARIO"
    if any(k in n for k in ("exclusi", "pobresa", "pobreza", "menjador", "inclusi")):
        return "INCLUSION_SOCIAL"

    return "VOLUNTARIADO_Y_PARTICIPACION_COMUNITARIA"


def extract(source: str | Path | list[dict]) -> Extraction:
    out = Extraction(fuente="CATALUNYA")
    if isinstance(source, (str, Path)):
        tree = ET.parse(source)
        root = tree.getroot()
        rows = []
        for el in root.findall(".//entitat") or root:
            if el.tag != "entitat":
                continue
            rows.append({c.tag: (c.text or "") for c in el})
    else:
        rows = source

    for fila, row in enumerate(rows, 1):
        out.total += 1
        nombre = clean(row.get("nom_de_l_entitat"))
        if not nombre:
            out.reject(fila, "valor faltante: nombre", row)
            continue

        # Código postal a 5 dígitos
        cp = clean(row.get("codi_postal"))
        if cp.isdigit() and len(cp) < 5:
            cp = cp.zfill(5)
        
        # Mapping prefijo postal -> provincia usando el diccionario local de las 52 provincias
        provincia = PROVINCIAS.get(cp[:2], "") if len(cp) >= 2 else ""

        # Clasificación del ámbito a partir de NOM DE L'ENTITAT
        ambito = _clasificar_ambito(nombre)

        # Contacto: SOLAMENTE la columna tel_fon (según plantilla de mapping CAT)
        contacto = clean(row.get("tel_fon"))

        out.add(fila, make_record(
            nombre=nombre,
            ambito=ambito,
            direccion=clean(row.get("adre_a")),
            codigo_postal=cp,
            # longitud y latitud se dejan None: pendiente del bot de enriquecimiento
            longitud=None,
            latitud=None,
            descripcion="",
            contacto=contacto,
            url=clean(row.get("web")),
            localidad=clean(row.get("municipi")),
            provincia=provincia,
            fuente="CATALUNYA",
        ))

    return depurar(out)
