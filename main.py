"""Punto de entrada: `python3 main.py` (Windows: `py main.py`).

La primera vez prepara todo solo: busca un Python >= 3.10, crea el entorno `.venv`, instala
`requirements.txt` y pide la DATABASE_URL para crear `.env`. Después solo arranca la app.
Este fichero no usa sintaxis moderna para poder avisar también desde Pythons antiguos.
"""
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
REQS = ROOT / "requirements.txt"
ENV = ROOT / ".env"
MINIMO = (3, 10)
CANDIDATOS = ["python3.15", "python3.14", "python3.13", "python3.12", "python3.11", "python3.10", "python3", "python"]


def _venv_python() -> Path:
    return VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _version_valida(python) -> bool:
    check = "import sys; sys.exit(sys.version_info < {})".format(MINIMO)
    try:
        return subprocess.run([str(python), "-c", check], capture_output=True).returncode == 0
    except OSError:
        return False


def _buscar_python():
    """Un Python >= 3.10 del sistema para crear el entorno (el actual, si vale)."""
    if sys.version_info >= MINIMO:
        return sys.executable
    if os.name == "nt" and shutil.which("py"):
        for v in ("3.15", "3.14", "3.13", "3.12", "3.11", "3.10"):
            if subprocess.run(["py", "-" + v, "-c", "pass"], capture_output=True).returncode == 0:
                return subprocess.check_output(["py", "-" + v, "-c", "import sys; print(sys.executable)"],
                                               text=True).strip()
    for nombre in CANDIDATOS:
        ruta = shutil.which(nombre)
        if ruta and _version_valida(ruta):
            return ruta
    sys.exit("\nNecesitas Python {}.{} o superior (este es {}).\n"
             "  macOS:   brew install python@3.12   (o descárgalo de python.org)\n"
             "  Windows: descárgalo de python.org y marca 'Add python.exe to PATH'\n"
             "Después vuelve a ejecutar: python3 main.py\n".format(*MINIMO, sys.version.split()[0]))


def _preparar_entorno() -> None:
    py = _venv_python()
    if py.exists() and not _version_valida(py):  # entorno roto o de un Python antiguo
        print("El entorno .venv no sirve; se vuelve a crear.")
        shutil.rmtree(VENV)
    if not py.exists():
        print("Creando el entorno .venv (solo la primera vez)...")
        subprocess.check_call([_buscar_python(), "-m", "venv", str(VENV)])

    # Se reinstala solo si requirements.txt ha cambiado (p. ej. tras un git pull)
    marca = VENV / ".requirements.sha1"
    huella = hashlib.sha1(REQS.read_bytes()).hexdigest()
    if not marca.exists() or marca.read_text() != huella:
        print("Instalando dependencias (la primera vez tarda unos minutos)...")
        subprocess.check_call([str(py), "-m", "pip", "install", "-q", "--disable-pip-version-check",
                               "-r", str(REQS)])
        marca.write_text(huella)


def _preparar_env() -> None:
    texto = ENV.read_text(encoding="utf-8") if ENV.exists() else ""
    url = next((l.split("=", 1)[1].strip() for l in texto.splitlines()
                if l.strip().startswith("DATABASE_URL=")), "")
    if url and "USUARIO:PASSWORD" not in url:
        return
    if not sys.stdin.isatty():
        sys.exit("Falta DATABASE_URL en .env (pídesela al equipo por privado).")
    try:
        url = input("\nPega la DATABASE_URL que te pasó el equipo y pulsa Enter:\n> ").strip()
    except (EOFError, KeyboardInterrupt):
        sys.exit("\nCancelado: sin DATABASE_URL no se puede conectar a la BD.")
    if not url.startswith("postgres"):
        sys.exit("Eso no parece una DATABASE_URL (debe empezar por postgresql://).")
    plantilla = (ROOT / ".env.example").read_text(encoding="utf-8")
    lineas = [("DATABASE_URL=" + url) if l.startswith("DATABASE_URL=") else l for l in plantilla.splitlines()]
    ENV.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("Guardada en .env\n")


def main() -> None:
    _preparar_entorno()
    _preparar_env()
    if Path(sys.prefix).resolve() != VENV.resolve():
        # Se relanza con el Python del entorno, da igual con qué Python se haya llamado
        sys.exit(subprocess.call([str(_venv_python()), str(Path(__file__).resolve())] + sys.argv[1:]))

    sys.path.insert(0, str(ROOT / "src"))

    # Si en el futuro queréis abrir la UI, podéis pasarle --ui por terminal --> 2a entrega
    if "--ui" in sys.argv:
        from ongfinder.app import run
        run()
        return

    
    # --- FLUJO DE INTEGRACIÓN ETL (PRIMERA ENTREGA) ---
    print("\n" + "=" * 60)
    print("🚀 INICIANDO PROCESO DE INTEGRACIÓN Y CARGA ETL EN POSTGRESQL")
    print("=" * 60)
    from ongfinder.services.carga import cargar_fuente
    from ongfinder.extractors.fuentes import FUENTES, set_modo, MODO_MUESTRAS
    # Usamos el modo de muestra (pocos registros para pruebas rápidas con el bot)
    set_modo(MODO_MUESTRAS)
    for nombre_fuente in FUENTES.keys():
        print(f"\n📦 [EXTRACCIÓN & ENRIQUECIMIENTO] Fuente: {nombre_fuente}")
        try:
            informe = cargar_fuente(nombre_fuente)
            print(f"   ✅ Cargados en BD : {informe.get('cargados', 0)}")
            print(f"   🔧 Reparados      : {informe.get('reparados', 0)}")
            print(f"   ❌ Rechazados     : {informe.get('rechazados', 0)}")
        except Exception as e:
            print(f"   ❌ Error procesando {nombre_fuente}: {e}")
    print("\n" + "=" * 60)
    print("✨ CARGA ETL COMPLETADA CON ÉXITO EN EL ALMACÉN DE DATOS")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
