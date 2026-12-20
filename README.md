# ONG Finder (IEI)

Buscador de ONGD de la Comunitat Valenciana (CSV), Catalunya (XML) y Canarias (JSON).

| Servicio | Puerto | Qué hace |
|---|---|---|
| Wrapper CV | 8001 | Sirve el CSV de la CV en JSON, sin transformar |
| Wrapper CAT | 8002 | Sirve el XML de Cataluña en JSON, sin transformar |
| Wrapper CAN | 8003 | Sirve el JSON de Canarias tal cual |
| API de búsqueda | 8000 | Consulta el almacén (formulario y mapa) |
| API de carga | 8010 | Pide los datos a los wrappers, los extrae y los guarda en el almacén |
| Front-end | 8080 | `busqueda.html` (formulario + mapa Leaflet) y `carga.html` |

Cada API tiene su documentación OpenAPI/Swagger en `http://localhost:<puerto>/docs`.

## Puesta en marcha

1. Instala las dependencias (mejor dentro de un entorno virtual):

   ```bash
   pip install -r requirements.txt
   ```

2. Copia `.env.example` a `.env` y rellena `DATABASE_URL` y `GEMINI_API_KEY`.
   `.env` está en `.gitignore`: no subas credenciales al repo.

3. El bot de coordenadas usa Selenium con **Firefox**: tiene que estar instalado.

4. Arranca todo:

   ```bash
   python main.py
   ```

   Levanta los 3 wrappers, las 2 APIs y el front-end, espera a que respondan y abre
   `http://localhost:8080/busqueda.html`. **Ctrl+C** lo para todo.

   - En la máquina virtual: `python main.py --host 0.0.0.0` (acepta conexiones de otros equipos;
     el front-end llama a las APIs en la misma IP desde la que se abre la página).
   - `--sin-navegador` para no abrir el navegador.
   - En Windows también vale `scripts\arrancar.ps1`, que hace lo mismo.
   - En Mac/Linux también vale `./scripts/arrancar.sh` (guarda la salida de cada servicio en `logs/`;
     `HOST=0.0.0.0` para la máquina virtual y `PUERTO_WEB=8090` si el 8080 está ocupado).

## Carga desde consola (archivos de la Entrega 1)

```bash
python main.py --entrega
```

Arranca los wrappers y pregunta qué fuente cargar. **Vacía la BD antes de cargar** y, con una sola
fuente (opciones 1, 2 y 3), genera `entrega1/Informe_XXX.txt` (insertados, reparados y rechazados)
y `entrega1/Datos_XXX.txt` (volcado de las tablas).

Lo extraído se guarda en `data/extraidos/`. Detalles de la implementación: [docs/GUIA.md](docs/GUIA.md);
cambios tras la corrección de la entrega 1: [docs/CAMBIOS_ENTREGA1.md](docs/CAMBIOS_ENTREGA1.md).
