# ONG Finder (IEI)

Extractores que pasan las fuentes de datos (CSV, JSON y XML) al esquema global de la BD.

## Ejecutar la aplicación

Instala las dependencias (incluidas las de la API):

```bash
pip install -r requirements.txt
```

Para procesar Canarias, primero abre una terminal en la raíz del proyecto y arranca su wrapper API:

```bash
uvicorn ongfinder.wrappers.wrapper_can:app --app-dir src --reload --port 8003
```

Deja esa terminal abierta mientras uses la aplicación. El wrapper estará disponible en
`http://127.0.0.1:8003/entidades` y su documentación interactiva en `http://127.0.0.1:8003/docs`.

Abre una segunda terminal, también en la raíz del proyecto, y ejecuta:

```bash
python main.py
```

Elige `2 - Canarias` en el menú. También debes tener el wrapper iniciado si eliges `4 - Todas`,
porque esa opción procesa Canarias. Para las opciones `1` y `3` no hace falta arrancar este wrapper.

Los resultados se guardan en `data/extraidos/`. Qué hay que implementar y cómo: [docs/GUIA.md](docs/GUIA.md).

`.env` (con la `DATABASE_URL`) está en `.gitignore`. No subas credenciales al repo.
