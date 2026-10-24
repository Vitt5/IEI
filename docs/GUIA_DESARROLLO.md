# Guía de desarrollo – ONG Finder

## 1. Entorno
```bash
python3 main.py                    # Windows: py main.py
```
`main.py` crea `.venv`, instala `requirements.txt` (y lo reinstala si cambia) y pide la `DATABASE_URL`
para crear `.env`. Si añades una librería, apúntala en `requirements.txt` y al resto se les instalará
sola en el siguiente arranque.

## 2. Arquitectura: quién hace qué
La regla principal es que **la UI no habla con la BD ni con ficheros directamente**.

```
ui/  ──►  db/repository.py  ──►  PostgreSQL
 │
 └──►  services/carga.py  ──►  extractors/  (fuentes reales → registros + informe ETL)
 │                        └──►  loaders/     (CSV, JSON, XML sueltos → objetos Entidad)
 └──►  services/ (geocodificación, IA)
 └──►  bots/     (Playwright)
```
- `models.py`: las dataclasses `Entidad`, `Localidad` y `Provincia` del esquema global, y `AMBITOS` (los valores del enum `ambito_enum`).
- `extractors/`: un extractor por fuente real (CV, Canarias), con su mapping y la validación/reparación del ETL. Las fuentes y sus ficheros están en `extractors/fuentes.py`.
- `services/carga.py`: punto único de carga que usa la UI (y la API). Decide si un fichero es de una fuente (extractor), un JSON ya extraído o un fichero genérico (loaders), y siempre devuelve un informe.
- `loaders/`: leen cada formato genérico y lo convierten a `Entidad`. Los alias de campos y el mapeo de ámbitos al enum están en `loaders/base.py`; los códigos INE de provincia, en `loaders/provincias.py`.
- `db/`: conexión, `schema.sql` y las consultas en `repository.py`. Los códigos de provincia, localidad y entidad los asigna la BD (`SERIAL`); una entidad se identifica por nombre + localidad + ámbito. Toda escritura pasa por `repository.upsert_records`.
- `data/ejemplos/`: ficheros pequeños (CSV, JSON, XML) para probar la importación; son los que ofrece la tarjeta «Datos de ejemplo». `tests/test_loaders.py` comprueba que cargan enteros.
- `ui/`: ventanas y mapa. Solo muestra datos y recoge acciones del usuario.
- `services/` y `bots/`: lógica externa (APIs, web scraping) sin código de interfaz.

## 3. Orden recomendado de trabajo
1. **Datos y BD.** Ampliar los ficheros de `data/` o conseguir los reales de la asignatura. Ajustar `schema.sql` y `models.py` a los campos que pida el enunciado. Cada cambio de esquema hay que avisarlo al equipo, porque la BD es compartida.
2. **Loaders.** Añadir los alias que falten. Si un fichero tiene otra estructura (por ejemplo XML con atributos o anidado), tocar solo su loader. Añadir un test por cada caso nuevo en `tests/`.
3. **Búsqueda.** Probar en `repository.search` los filtros de ámbito, texto y radio. Si la BD crece, valorar un índice en `(lat, lon)` o PostGIS.
4. **Interfaz.** Mejorar la tabla, la ficha de detalle de una ONG y la selección de ámbitos. Al seleccionar una fila se puede centrar el mapa en esa ONG.
5. **Geolocalización inversa.** Al hacer clic en el mapa, llamar a `services/geocoding.reverse_geocode` y mostrar municipio y dirección. Después, `bots/reverse_geocode_bot.py` con Playwright como alternativa o ampliación.
6. **IA.** Implementar `services/ai_client.py`: dado un ámbito, pedir a la API una descripción. Poner la clave en `.env`.

## 4. Convenciones
- Los nombres de campos van en español y en minúscula, como en `Entidad`.
- Las llamadas lentas (red, BD, IA, bot) no deben bloquear la ventana. Cuando las uséis desde la UI, ejecutadlas en un `QThread` o `QRunnable`.
- Nominatim permite como máximo 1 petición por segundo y exige un `User-Agent`.
- Los errores se capturan en la UI y se muestran con un `QMessageBox`, como ya hace `main_window.py`.
- Los tests de loaders y de lógica no deben necesitar BD ni red.

## 5. Trabajo en equipo con git
- No hacer commit directo a `main`. Cada tarea va en su rama: `git checkout -b feature/bot-geolocalizacion`.
- Antes de empezar: `git pull`. Para integrar: Pull Request y que otro lo revise.
- Commits pequeños y con mensaje claro.
- Repartir por módulos para evitar conflictos: por ejemplo, una persona en loaders, otra en UI y otra en bot e IA.
- **Nunca** subir `.env`, claves ni contraseñas. Si se sube una por error, hay que rotarla.

## 6. Distribución (cuando funcione)
Para generar un ejecutable por sistema operativo se puede usar PyInstaller:
```bash
pip install pyinstaller
pyinstaller --noconfirm --windowed --name ONGFinder main.py --paths src
```
Hay que compilar en cada sistema operativo, porque no se puede generar el de Windows desde macOS. El `.env` no se incluye en el ejecutable y debe colocarse junto a él.

## 7. Lista de tareas inicial
- [ ] Conseguir los datasets reales (CSV, JSON y XML) y adaptar los loaders
- [x] Definir los ámbitos oficiales de las ONG (enum `ambito_enum`)
- [ ] Ficha de detalle de cada ONG
- [ ] Reverse geocoding al hacer clic en el mapa
- [ ] Bot con Playwright
- [ ] Integración con la API de IA
- [ ] Hilos para las operaciones lentas
- [ ] Tests de `repository` con una BD de pruebas
- [ ] Empaquetado con PyInstaller
