"""Bot de IA: asigna el ámbito a los registros que no lo traen de la fuente (hoy, toda Cataluña).

Se llama desde main.py (NUNCA desde un extractor), justo después del límite de pruebas y antes
del filtro "sin ámbito". Sirve para cualquier fuente: solo toca los registros con ambito = None.

PENDIENTE DE IMPLEMENTAR. Mientras tanto devuelve los registros sin cambios, así que Cataluña
sigue descartándose con el motivo "sin ámbito" y el resto del programa funciona igual.
"""
from ongfinder.models import AMBITOS


def asignar_ambitos(registros: list[dict]) -> list[dict]:
    """Rellena "ambito" en los registros que lo tienen a None. Devuelve la misma lista."""

    """Lo que espera main:
      - Solo se modifican los registros con r["ambito"] is None.
      - El valor asignado TIENE que ser una clave de AMBITOS (p. ej. "MIGRACION"); si la IA
        devuelve otra cosa, o dice que no encaja en ninguno, se deja en None (main lo descarta).
      - Cuando se asigne, añadir el aviso al informe de reparados:
            r["reparaciones"].append(f"ámbito {ambito} asignado por IA a partir del nombre")
      - Si falla la API (sin clave, sin red...), avisar con print y dejar None: no tumbar main.
    """
    for r in registros:
        if r["ambito"] is not None:
            continue
        # TODO: preguntar a la IA con r["nombre"] (y r["descripcion"], r["url"] si ayudan)
        #       cuál de las claves de AMBITOS le corresponde, validar la respuesta y asignarla.
        pass
    return registros


def _ambito_valido(respuesta: str) -> str | None:
    """Limpia la respuesta de la IA y la devuelve al main solo si es una clave de AMBITOS."""
    ambito = respuesta.strip().upper()
    return ambito if ambito in AMBITOS else None
