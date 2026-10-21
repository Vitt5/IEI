"""Wrapper para la fuente de datos de Canarias (JSON).

Implementa el mapping semántico especificado para el esquema origen CANARIAS
(Plantilla de definición de mapping semántico - Equipo 12.02).
"""
import json
import logging
from pathlib import Path
from typing import Any

from ongfinder.models import Ong

logger = logging.getLogger(__name__)


class CanariasWrapper:
    """Wrapper para la fuente de datos abierta del Gobierno de Canarias."""

    FUENTE_NAME = "Canarias"

    def __init__(self, fuente_name: str = FUENTE_NAME):
        self.fuente_name = fuente_name

    @staticmethod
    def _limpiar_valor(val: Any) -> str:
        """Limpia cadenas descartando valores nulos o el centinela '_U' de Canarias."""
        if val is None:
            return ""
        s = str(val).strip()
        if s == "_U" or s.lower() == "null" or s.lower() == "none":
            return ""
        return s

    @staticmethod
    def map_ambito(area: str, subarea: str) -> str:
        """Mapea las áreas y subáreas de Canarias a los 12 ámbitos oficiales globales."""
        area_clean = area.strip() if area else ""
        subarea_clean = subarea.strip() if subarea else ""

        # Mapeos directos por area_nombre
        if area_clean == "Tercera Edad":
            return "Mayores"
        if area_clean == "Discapacidad":
            return "Discapacidad"
        if area_clean in ("Menores Y Juventud", "Menores Y Joventud"):
            return "Infancia_Y_Juventud"
        if area_clean == "Mujer":
            return "Mujer"
        if area_clean in ("Exclusión Social", "Exclusion Social"):
            return "Inclusion_Social"
        if area_clean == "Centros Ocupacionales":
            return "Empleo_E_Insercion_Laboral"
        if area_clean == "Voluntariado":
            return "Voluntariado_Y_Participacion_Comunitaria"

        # Si area_nombre es "Varios" (o no mapea directo), fijarse en subarea_nombre
        subarea_lower = subarea_clean.lower()
        if "migra" in subarea_lower:
            return "Migracion"
        if "trabajadores" in subarea_lower or "universidades" in subarea_lower or "colegios profesionales" in subarea_lower:
            return "Educacion_Y_Formacion"
        if "enfermos" in subarea_lower or "socio-sanitaria" in subarea_lower or "sociosanitaria" in subarea_lower or "autoayuda" in subarea_lower:
            return "Salud_Y_Atencion_Sociosanitaria"
        if "culturales" in subarea_lower or "deportivas" in subarea_lower or "socio-culturales" in subarea_lower:
            return "Cultura_Y_Desarrollo_Comunitario"

        # Otras subáreas presentes en Canarias cuando area es 'Varios'
        if "comedores" in subarea_lower or "inserción social" in subarea_lower or "insercion social" in subarea_lower or "lgtbi" in subarea_lower:
            return "Inclusion_Social"
        if "vecinos" in subarea_lower or "juveniles" in subarea_lower:
            return "Infancia_Y_Juventud"
        if "drogodependencia" in area_clean.lower() or "drogodependencia" in subarea_lower:
            return "Salud_Y_Atencion_Sociosanitaria"
        if "ciencia" in subarea_lower or "medio ambiente" in subarea_lower:
            return "Cultura_Y_Desarrollo_Comunitario"

        return "Voluntariado_Y_Participacion_Comunitaria"

    def formatear_direccion(self, item: dict) -> str:
        """Concatena direccion_tipo_via, direccion_nombre_via, direccion_numero y direccion_complemento."""
        tipo = self._limpiar_valor(item.get("direccion_tipo_via"))
        nombre = self._limpiar_valor(item.get("direccion_nombre_via"))
        numero = self._limpiar_valor(item.get("direccion_numero"))
        complemento = self._limpiar_valor(item.get("direccion_complemento"))

        partes_calle = [p for p in (tipo, nombre) if p]
        calle = " ".join(partes_calle) if partes_calle else ""

        elementos = []
        if calle:
            elementos.append(calle)
        if numero:
            elementos.append(numero)
        if complemento:
            elementos.append(complemento)

        return ", ".join(elementos)

    def transformar_item(self, item: dict) -> Ong | None:
        """Aplica el mapping semántico a un registro individual de Canarias."""
        nombre = self._limpiar_valor(item.get("denominacion"))
        if not nombre:
            return None

        area = self._limpiar_valor(item.get("area_nombre"))
        subarea = self._limpiar_valor(item.get("subarea_nombre"))
        ambito = self.map_ambito(area, subarea)

        direccion = self.formatear_direccion(item)
        contacto = self._limpiar_valor(item.get("telefono_1"))
        web = self._limpiar_valor(item.get("pagina_web"))
        if web and not web.startswith("http://") and not web.startswith("https://"):
            web = f"https://{web}"

        municipio = self._limpiar_valor(item.get("direccion_municipio_nombre"))
        provincia = self._limpiar_valor(item.get("direccion_provincia_nombre"))

        return Ong(
            nombre=nombre,
            ambito=ambito,
            descripcion="",
            direccion=direccion,
            municipio=municipio,
            provincia=provincia,
            codigo_postal="",  # Se deja para robot / bot / geocoder
            lat=None,          # Robot / Bot
            lon=None,          # Robot / Bot
            web=web,
            contacto=contacto,
            fuente=self.fuente_name,
        )

    def load(self, source: str | Path | list[dict]) -> list[Ong]:
        """Carga y transforma registros desde archivo o lista JSON."""
        if isinstance(source, (str, Path)):
            path = Path(source)
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        else:
            data = source

        if isinstance(data, dict):
            # En caso de estar anidado bajo alguna clave
            data = next(iter(data.values()))

        ongs: list[Ong] = []
        for raw in data:
            if not isinstance(raw, dict):
                continue
            ong = self.transformar_item(raw)
            if ong:
                ongs.append(ong)

        return ongs

