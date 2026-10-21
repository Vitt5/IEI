# ONG Finder (IEI)

Aplicación de escritorio multiplataforma (Windows/macOS/Linux) en Python + PySide6 para buscar
ONG por mapa o por ámbito. Importa datos desde CSV, JSON y XML a una BD PostgreSQL (Neon).

## Puesta en marcha
```bash
git clone <repo> && cd IEI_proyect
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # y rellena DATABASE_URL (te la pasa el equipo por privado)
python main.py
pytest                           # tests de los loaders (no necesitan BD)
```
Desde la app: **Importar fichero…** y elige los de `data/ejemplos/` (o carga las fuentes reales desde Administración). Clic en el mapa fija un punto; el radio
filtra las ONG cercanas.

## Estructura
- `src/ongfinder/loaders/` – lectores CSV/JSON/XML con normalización de campos
- `src/ongfinder/db/` – conexión, esquema SQL y repositorio (búsqueda por ámbito/texto/radio)
- `src/ongfinder/ui/` – ventana principal y mapa Leaflet (QWebEngine)
- `src/ongfinder/services/` – geocodificación inversa (Nominatim) y cliente IA (stub)
- `src/ongfinder/bots/` – bot Playwright de geolocalización inversa (stub)

## Seguridad
`.env` está en `.gitignore`. No subas credenciales al repo.
