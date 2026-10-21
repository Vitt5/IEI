"""Wrapper para la fuente de datos de Catalunya (XML).

Implementa el mapping semántico especificado para el esquema origen CAT
(Plantilla de definición de mapping semántico - Catalunya).
"""
import logging
import os
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import requests

from ongfinder.models import Ong
from ongfinder.wrappers.ambitos import AMBITOS_OFICIALES
from ongfinder.wrappers.provincias import provincia_desde_cp

logger = logging.getLogger(__name__)


def _quitar_tildes(texto: str) -> str:
    """Elimina acentos y diacríticos para comparaciones de texto robustas."""
    return "".join(
        c for c in unicodedata.normalize("NFD", texto)
        if unicodedata.category(c) != "Mn"
    ).lower()


class CatalunyaWrapper:
    """Wrapper para la fuente de datos abierta de ONGD de la Generalitat de Catalunya."""

    FUENTE_NAME = "Catalunya"

    def __init__(self, fuente_name: str = FUENTE_NAME, gemini_api_key: str | None = None):
        self.fuente_name = fuente_name
        self.gemini_api_key = gemini_api_key or os.getenv("GEMINI_API_KEY", "")
        self._cache_ambitos: dict[str, str] = {}

    @staticmethod
    def _limpiar_texto(val: Any) -> str:
        """Limpia cadenas de texto vacías o nulas."""
        if val is None:
            return ""
        s = str(val).strip()
        if s.lower() in ("null", "none"):
            return ""
        return s

    def clasificar_con_heuristica(self, nombre: str) -> str:
        """Clasificador heurístico basado en palabras clave en catalán y español.
        
        Sirve como clasificador local de alta velocidad y fallback cuando no hay API key de Gemini.
        """
        n = _quitar_tildes(nombre)

        if any(k in n for k in ("salut mental", "salud mental", "psiquiatr", "psicol")):
            return "Salud_Mental"
        if any(k in n for k in ("gent gran", "avis", "tercera edad", "mayores", "ancian", "geriatri", "vellesa")):
            return "Mayores"
        if any(k in n for k in ("discapacit", "minusval", "sord", "cec", "cieg", "paralisi", "autism", "down", "disminu")):
            return "Discapacidad"
        if any(k in n for k in ("infan", "jov", "nen", "menor", "lleure", "puericult", "pediatric", "orfe")):
            return "Infancia_Y_Juventud"
        if any(k in n for k in ("dona", "dones", "mujer", "mujeres", "femen", "matern", "parto")):
            return "Mujer"
        if any(k in n for k in ("refugi", "migra", "asil", "acollida", "inmigra", "sahara", "palestin", "saharaui", "migrant")):
            return "Migracion"
        if any(k in n for k in ("laboral", "treball", "empleo", "insercio", "ocupacio", "sindica")):
            return "Empleo_E_Insercion_Laboral"
        if any(k in n for k in ("salut", "salud", "metg", "medic", "farmac", "sanitar", "oncolog", "cancer", "malalt", "sida", "hospital", "vih")):
            return "Salud_Y_Atencion_Sociosanitaria"
        if any(k in n for k in ("educa", "formaci", "ensenyament", "alfabetitz", "escola", "universit", "pedagogi")):
            return "Educacion_Y_Formacion"
        if any(k in n for k in ("cultur", "art", "music", "teatre", "patrimoni", "medi ambient", "ecolog", "natura")):
            return "Cultura_Y_Desarrollo_Comunitario"
        if any(k in n for k in ("exclusi", "pobresa", "pobreza", "menjador", "inclusi", "vulnerab", "alberg")):
            return "Inclusion_Social"

        return "Voluntariado_Y_Participacion_Comunitaria"

    def clasificar_con_gemini(self, nombre: str) -> str | None:
        """Clasifica el nombre de la entidad en uno de los 12 ámbitos oficiales usando la API de Gemini."""
        if not self.gemini_api_key:
            return None

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={self.gemini_api_key}"
        prompt = (
            f"Clasifica la siguiente ONG según su nombre en exactamente uno de estos 12 ámbitos oficiales:\n"
            f"{', '.join(AMBITOS_OFICIALES)}.\n"
            f"Nombre de la ONG: \"{nombre}\"\n"
            f"Responde ÚNICAMENTE con el nombre exacto de la categoría seleccionada."
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.0, "maxOutputTokens": 30},
        }

        try:
            resp = requests.post(url, json=payload, timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                for ambito in AMBITOS_OFICIALES:
                    if ambito.lower() in text.lower():
                        return ambito
        except Exception as e:
            logger.warning("Error llamando a la API de Gemini para clasificar ámbito: %s", e)

        return None

    def clasificar_ambito(self, nombre: str) -> str:
        """Determina el ámbito de la ONG usando Gemini (si hay API key) o heurística de fallback."""
        if nombre in self._cache_ambitos:
            return self._cache_ambitos[nombre]

        res = None
        if self.gemini_api_key:
            res = self.clasificar_con_gemini(nombre)

        if not res:
            res = self.clasificar_con_heuristica(nombre)

        self._cache_ambitos[nombre] = res
        return res

    def transformar_entidad(self, elem: ET.Element) -> Ong | None:
        """Aplica el mapping semántico a un elemento <entitat> del XML de Catalunya."""
        nombre = self._limpiar_texto(elem.findtext("nom_de_l_entitat"))
        if not nombre:
            return None

        direccion = self._limpiar_texto(elem.findtext("adre_a"))
        cp_raw = self._limpiar_texto(elem.findtext("codi_postal"))
        codigo_postal = cp_raw.zfill(5) if cp_raw.isdigit() else cp_raw

        # Mapear provincia usando los dos primeros dígitos del código postal según diccionario local
        provincia = provincia_desde_cp(codigo_postal)

        municipio = self._limpiar_texto(elem.findtext("municipi"))
        contacto = self._limpiar_texto(elem.findtext("tel_fon")) or self._limpiar_texto(elem.findtext("tel_fon_m_bil"))

        web = self._limpiar_texto(elem.findtext("web"))
        if web and not web.startswith("http://") and not web.startswith("https://"):
            web = f"https://{web}"

        # Clasificación semántica del ámbito
        ambito = self.clasificar_ambito(nombre)

        return Ong(
            nombre=nombre,
            ambito=ambito,
            descripcion="",    # En el mapping: 'No es relevante - No se usará para llenar el esquema origen'
            direccion=direccion,
            municipio=municipio,
            provincia=provincia,
            codigo_postal=codigo_postal,
            lat=None,          # En el mapping: 'Usar API de Google maps'
            lon=None,          # En el mapping: 'Usar API de Google maps'
            web=web,
            contacto=contacto,
            fuente=self.fuente_name,
        )

    def load(self, source: str | Path | bytes | ET.Element) -> list[Ong]:
        """Carga y transforma entidades desde archivo XML o elemento raíz ElementTree."""
        if isinstance(source, (str, Path)):
            tree = ET.parse(source)
            root = tree.getroot()
        elif isinstance(source, bytes):
            root = ET.fromstring(source)
        elif isinstance(source, ET.Element):
            root = source
        else:
            raise TypeError(f"Tipo de fuente no soportado: {type(source)}")

        ongs: list[Ong] = []
        for elem in root.findall(".//entitat") or root:
            if elem.tag != "entitat":
                continue
            ong = self.transformar_entidad(elem)
            if ong:
                ongs.append(ong)

        return ongs

