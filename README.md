# ONG Finder (IEI)

Extractores que pasan las fuentes de datos (CSV, JSON y XML) al esquema global de la BD.

## Ejecutar la aplicación

Instala las dependencias (incluidas las de la API):

```bash
pip install -r requirements.txt
```

Lanzar script para lanzar todas las apis

``` bash
powershell -ExecutionPolicy Bypass -File scripts/arrancar.ps1
```
Luego abrir la página web en
http://localhost:8080/busqueda.html

```bash
python main.py
```

Elige `2 - Canarias` en el menú. También debes tener el wrapper iniciado si eliges `4 - Todas`,
porque esa opción procesa Canarias. Para las opciones `1` y `3` no hace falta arrancar este wrapper.

Los resultados se guardan en `data/extraidos/`. Qué hay que implementar y cómo: [docs/GUIA.md](docs/GUIA.md).

`.env` (con la `DATABASE_URL`) está en `.gitignore`. No subas credenciales al repo.
