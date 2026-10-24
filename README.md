# ONG Finder (IEI)

Aplicación de escritorio multiplataforma (Windows/macOS/Linux) en Python + PySide6 para buscar
ONG por mapa o por ámbito. Importa datos desde CSV, JSON y XML a una BD PostgreSQL (Neon).

## Puesta en marcha
Solo hace falta **Python 3.10 o superior** e internet (la BD está en Neon; no hay que instalar PostgreSQL).

```bash
git clone https://github.com/Vitt5/IEI.git
cd IEI
python3 main.py          # Windows: py main.py
```

La primera vez `main.py` lo prepara todo solo: crea el entorno `.venv`, instala `requirements.txt`
(tarda unos minutos) y te pide la `DATABASE_URL`, que te pasa el equipo por privado. Las siguientes
veces arranca directamente, y si tras un `git pull` cambian las dependencias, las instala solo.
No hace falta activar ningún entorno (tampoco importa que esté activo el `(base)` de Anaconda).

Si dice que tu Python es antiguo: macOS `brew install python@3.12` (o python.org); Windows,
el instalador de python.org marcando *Add python.exe to PATH*.

Tests: `.venv/bin/python -m pytest` (Windows: `.venv\Scripts\python -m pytest`).

Desde la app, en **Administración**: carga las fuentes reales o importa los ficheros de prueba de
`data/ejemplos/`. Ojo: la BD es compartida, lo que importes o borres lo ve todo el equipo.

## Estructura
- `src/ongfinder/loaders/` – lectores CSV/JSON/XML con normalización de campos
- `src/ongfinder/db/` – conexión, esquema SQL y repositorio (búsqueda por ámbito/texto/radio)
- `src/ongfinder/ui/` – ventana principal y mapa Leaflet (QWebEngine)
- `src/ongfinder/services/` – geocodificación inversa (Nominatim) y cliente IA (stub)
- `src/ongfinder/bots/` – bot Playwright de geolocalización inversa (stub)

## Seguridad
`.env` está en `.gitignore`. No subas credenciales al repo.
