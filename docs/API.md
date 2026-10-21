# Documentación de las API

La documentación interactiva (OpenAPI) la genera FastAPI al arrancar el back-end: `/docs` y `/openapi.json`.
Este fichero resume el contrato y debe mantenerse al día cuando cambien las rutas.

## API de búsqueda (`ongfinder.api.routers.busqueda`)
| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/ambitos` | Ámbitos disponibles |
| GET | `/api/entidades` | Búsqueda por `localidad`, `codigo_postal`, `provincia`, `ambito` (+ `limit`, `offset`) |
| GET | `/api/entidades/mapa` | Entidades en la zona visible: `min_lat`, `max_lat`, `min_lon`, `max_lon` (+ `ambito`) |

## API de carga (`ongfinder.api.routers.carga`)
| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/carga/fuentes` | Fuentes cargables |
| POST | `/api/carga` | Carga las `fuentes` indicadas y devuelve el informe ETL (cargados, reparados, rechazados y detalle) |
| DELETE | `/api/almacen` | Borra todo el almacén |

## Wrappers (`ongfinder.wrappers`)
Una API por fuente, en su propio proceso/puerto, con `GET /entidades?limit&offset` que devuelve los registros en el esquema de origen.

| Wrapper | Puerto sugerido |
|---|---|
| CV | 8101 |
| Canarias | 8102 |
