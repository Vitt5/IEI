"""Arranca ONG Finder completo: python main.py

Levanta, cada uno en su proceso:
  - Wrapper CV       -> http://localhost:8001/docs   (CSV  -> JSON)
  - Wrapper CAT      -> http://localhost:8002/docs   (XML  -> JSON)
  - Wrapper CAN      -> http://localhost:8003/docs   (JSON -> JSON)
  - API de búsqueda  -> http://localhost:8000/docs
  - API de carga     -> http://localhost:8010/docs
  - Front-end        -> http://localhost:8080/busqueda.html  y  /carga.html
espera a que todos respondan, abre el navegador y se queda vigilándolos. Ctrl+C los para todos.

Escucha en todas las interfaces de red (0.0.0.0): funciona en este ordenador (localhost) y también
desde otros equipos con la IP de esta máquina, como en la máquina virtual de la demo.

Lo que se extrae se guarda en data/extraidos/ (<fuente>_origen.json, <fuente>.json, <fuente>_descartados.json).
"""
import json
import os
import signal
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.request import urlopen

# Asegurar codificación UTF-8 en stdout para terminales Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

# (nombre, puerto, módulo:app de uvicorn o None para el servidor del front-end, título que lo identifica)
WRAPPERS = [
    ("Wrapper CV", 8001, "ongfinder.wrappers.wrapper_cv:app", "Wrapper Comunitat Valenciana"),
    ("Wrapper CAT", 8002, "ongfinder.wrappers.wrapper_cat:app", "Wrapper Catalunya"),
    ("Wrapper CAN", 8003, "ongfinder.wrappers.wrapper_can:app", "Wrapper Canarias"),
]
APIS = [
    ("API de búsqueda", 8000, "ongfinder.apis.api_busqueda:app", "API de búsqueda"),
    ("API de carga", 8010, "ongfinder.apis.api_carga:app", "API de carga"),
]
FRONTEND = ("Front-end", 8080, None, "Buscador de ONGD")

HOST = "0.0.0.0"       # todas las interfaces: vale en local y desde otros equipos (máquina virtual)
ESPERA_ARRANQUE = 60   # segundos máximos para que un servicio empiece a responder


# ---------------------------------------------------------------------------
# Arranque y parada de los servicios
# ---------------------------------------------------------------------------

def puerto_ocupado(puerto: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", puerto)) == 0


def es_nuestro(puerto: int, app: str | None, titulo: str) -> bool:
    """True si lo que escucha en el puerto es ese mismo servicio (de un arranque anterior)."""
    try:
        if app is None:   # front-end: la página de búsqueda lleva el título en el <h1>
            with urlopen(f"http://127.0.0.1:{puerto}/busqueda.html", timeout=3) as r:
                return titulo in r.read().decode("utf-8", "replace")
        with urlopen(f"http://127.0.0.1:{puerto}/openapi.json", timeout=3) as r:
            return json.load(r).get("info", {}).get("title") == titulo
    except Exception:
        return False


def comando(puerto: int, app: str | None, host: str) -> list[str]:
    if app is None:
        return [sys.executable, "-m", "http.server", str(puerto), "--bind", host,
                "--directory", str(ROOT / "frontend")]
    return [sys.executable, "-m", "uvicorn", app, "--app-dir", "src", "--host", host, "--port", str(puerto)]


def arrancar(servicios: list[tuple], host: str) -> list[tuple[str, subprocess.Popen]]:
    """Lanza los servicios y espera a que respondan.

    Antes comprueba que sus puertos estén libres: si hay una copia anterior arrancada, estaría
    sirviendo el código viejo, así que no se reutiliza. Devuelve los procesos (nombre, proceso)."""
    ocupados = []
    for nombre, puerto, app, titulo in servicios:
        if puerto_ocupado(puerto):
            quien = "una copia anterior de ONG Finder" if es_nuestro(puerto, app, titulo) else "otro programa"
            ocupados.append(f"  - puerto {puerto} ({nombre}): lo usa {quien}")
    if ocupados:
        sys.exit("ERROR: hay puertos ocupados:\n" + "\n".join(ocupados) +
                 "\nPara ese programa (cierra su terminal o pulsa Ctrl+C en ella) y vuelve a lanzar main.py.")

    lanzados = []
    for nombre, puerto, app, _ in servicios:
        lanzados.append((nombre, subprocess.Popen(comando(puerto, app, host), cwd=ROOT)))
        print(f"  + {nombre:16} arrancando en el puerto {puerto}…")

    # Esperar a que todos acepten conexiones (las APIs crean las tablas de la BD al arrancar)
    pendientes = {nombre: puerto for nombre, puerto, *_ in servicios}
    procesos = dict(lanzados)
    limite = time.monotonic() + ESPERA_ARRANQUE
    while pendientes and time.monotonic() < limite:
        for nombre, puerto in list(pendientes.items()):
            if procesos[nombre].poll() is not None:
                parar(lanzados)
                sys.exit(f"\nERROR: {nombre} se ha cerrado al arrancar (mira el error justo encima).")
            if puerto_ocupado(puerto):
                del pendientes[nombre]
        time.sleep(0.3)
    if pendientes:
        parar(lanzados)
        sys.exit(f"\nERROR: no responden tras {ESPERA_ARRANQUE}s: {', '.join(pendientes)}")
    return lanzados


def parar(lanzados: list[tuple[str, subprocess.Popen]]) -> None:
    """Para los procesos lanzados por este script (no toca los que ya estaban arrancados)."""
    for _, p in lanzados:
        if p.poll() is None:
            p.terminate()
    for _, p in lanzados:
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()


def comprobar_env() -> None:
    """Sin DATABASE_URL las APIs no arrancan: mejor avisar antes de lanzar nada."""
    from ongfinder import config
    if not config.DATABASE_URL:
        sys.exit("ERROR: falta DATABASE_URL. Copia .env.example a .env y rellena la cadena de conexión.")
    if not os.getenv("GEMINI_API_KEY", "").strip():
        print("AVISO: falta GEMINI_API_KEY en .env: los registros sin ámbito (Cataluña y algunos de "
              "Canarias) se rechazarán al cargar.\n")


# ---------------------------------------------------------------------------
# Modo normal: toda la aplicación
# ---------------------------------------------------------------------------

def aplicacion() -> None:
    print("Arrancando ONG Finder…")
    lanzados = arrancar(WRAPPERS + APIS + [FRONTEND], HOST)
    try:
        web = f"http://localhost:{FRONTEND[1]}"
        print("\nTodo en marcha:")
        print(f"  Búsqueda (formulario + mapa) : {web}/busqueda.html")
        print(f"  Carga del almacén            : {web}/carga.html")
        for nombre, puerto, *_ in APIS + WRAPPERS:
            print(f"  {nombre:29}: http://localhost:{puerto}/docs")
        print("\n  (desde otro equipo, cambia 'localhost' por la IP de esta máquina)")
        print("\nPulsa Ctrl+C para pararlo todo.\n")
        webbrowser.open(f"{web}/busqueda.html")

        # Vigilar: si un servicio se cae, avisar y pararlo todo
        while True:
            for nombre, p in lanzados:
                if p.poll() is not None:
                    print(f"\nERROR: {nombre} se ha parado (código {p.returncode}). Se para el resto.")
                    return
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nParando servicios…")
    finally:
        parar(lanzados)
        print("Servicios parados.")


if __name__ == "__main__":
    # Parar con "kill" (SIGTERM, p. ej. en la VM) hace lo mismo que Ctrl+C: cierra todos los servicios
    signal.signal(signal.SIGTERM, signal.default_int_handler)

    comprobar_env()
    aplicacion()
