"""Bot de IA: asigna el ámbito a los registros que no lo traen de la fuente (hoy, toda Cataluña).

Se llama desde main.py (NUNCA desde un extractor), justo después del límite de pruebas y antes
del filtro "sin ámbito". Sirve para cualquier fuente: solo toca los registros con ambito = None.

Usa la API de Gemini. Necesita GEMINI_API_KEY en .env (opcional: GEMINI_MODEL para cambiar el modelo).
Si la API falla, el registro se queda sin ámbito y main lo descarta: nunca se tumba el programa.
"""
import json
import os
import socket
import time
import urllib.error
import urllib.request

from ongfinder import config  # noqa: F401  (carga el .env)
from ongfinder.models import AMBITOS

# Modelo "lite": suficiente para clasificar y mucho menos saturado que los flash grandes
MODELO = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODELO}:generateContent"

REINTENTOS = 2               # intentos por registro si la API está saturada (503) o limitada (429)
ESPERA_INICIAL = 2          # segundos; se duplica en cada reintento (5, 10, 20...)
ERRORES_TEMPORALES = (429, 500, 503)
ERRORES_FATALES = (400, 401, 403, 404)   # clave/modelo inválidos: no tiene sentido seguir


class _ErrorFatal(Exception):
    pass


def asignar_ambitos(registros: list[dict], informar: bool = True) -> list[dict]:
    """Rellena "ambito" en los registros que lo tienen a None. Devuelve la misma lista.

    Lo que espera main:
      - Solo se modifican los registros con r["ambito"] is None.
      - El valor asignado TIENE que ser una clave de AMBITOS (p. ej. "MIGRACION"); si la IA
        devuelve otra cosa, o dice que no encaja en ninguno, se deja en None (main lo descarta).
      - Cuando se asigne, se añade el aviso al informe de reparados.
      - Si falla la API (sin clave, sin red...), se avisa con print y se deja None.
    """
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("[bot IA] Falta GEMINI_API_KEY en .env: los registros sin ámbito se descartarán.")
        return registros

    cache: dict[str, str | None] = {}
    for r in registros:
        if r["ambito"] is not None:
            continue
        if r["nombre"] not in cache:
            try:
                respuesta = _preguntar_con_reintentos(api_key, r)
                cache[r["nombre"]] = _ambito_valido(respuesta)
                if cache[r["nombre"]] is None:
                    print(f"[bot IA] Respuesta no válida para '{r['nombre']}': {respuesta!r}")
            except _ErrorFatal as e:
                print(f"[bot IA] {e}")
                print("[bot IA] Se detiene la clasificación: el resto quedará sin ámbito.")
                return registros
            except Exception as e:
                print(f"[bot IA] Error con '{r['nombre']}': {e}")
                cache[r["nombre"]] = None
        ambito = cache[r["nombre"]]
        if ambito:
            r["ambito"] = ambito
            if informar:   # False en fuentes que nunca traen ámbito (Cataluña): no es reparación
                r["reparaciones"].append(f"sin ámbito en origen -> {ambito} asignado por IA a partir del nombre")
    return registros


def _preguntar_con_reintentos(api_key: str, r: dict) -> str:
    espera = ESPERA_INICIAL
    for intento in range(1, REINTENTOS + 1):
        try:
            return _preguntar(api_key, r)
        except urllib.error.HTTPError as e:
            motivo = _mensaje_error(e)
            if e.code in ERRORES_FATALES:
                raise _ErrorFatal(f"Error {e.code} de Gemini ({MODELO}): {motivo}") from e
            if e.code not in ERRORES_TEMPORALES or intento == REINTENTOS:
                raise RuntimeError(f"Error {e.code}: {motivo}") from e
            print(f"[bot IA] {e.code} con '{r['nombre']}' ({motivo[:60]}...). "
                  f"Reintento {intento}/{REINTENTOS - 1} en {espera}s")
        except (TimeoutError, socket.timeout, urllib.error.URLError) as e:
            if intento == REINTENTOS:
                raise RuntimeError(f"sin respuesta de la API: {e}") from e
            print(f"[bot IA] Sin respuesta para '{r['nombre']}'. "
                  f"Reintento {intento}/{REINTENTOS - 1} en {espera}s")
        time.sleep(espera)
        espera *= 2
    raise RuntimeError("reintentos agotados")


def _preguntar(api_key: str, r: dict) -> str:
    prompt = (
        "Clasifica esta ONG en exactamente uno de estos ámbitos: "
        f"{', '.join(AMBITOS)}. Elige siempre el que más se parezca a su actividad, aunque no "
        "encaje del todo. Responde NINGUNO solo si el nombre no da ninguna pista (vacío, un código...).\n"
        f"Nombre: {r['nombre']}\nNaturaleza: {r.get('descripcion', '')}\nWeb: {r.get('url', '')}\n"
        "Responde SOLO con la clave, sin nada más."
    )
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        # margen amplio: los modelos nuevos gastan tokens "pensando" antes de responder
        "generationConfig": {"temperature": 0.0, "maxOutputTokens": 1024},
    }).encode()
    req = urllib.request.Request(GEMINI_URL, data=body, headers={
        "Content-Type": "application/json", "x-goog-api-key": api_key})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.load(resp)
    partes = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    # se ignoran las partes de "pensamiento"; solo cuenta el texto de la respuesta
    return "".join(p.get("text", "") for p in partes if not p.get("thought"))


def _mensaje_error(e: urllib.error.HTTPError) -> str:
    try:
        return json.loads(e.read())["error"]["message"]
    except Exception:
        return str(e)


def _ambito_valido(respuesta: str) -> str | None:
    """Limpia la respuesta de la IA y la devuelve al main solo si es una clave de AMBITOS."""
    ambito = respuesta.strip().strip("`.\"'*").upper()
    return ambito if ambito in AMBITOS else None
