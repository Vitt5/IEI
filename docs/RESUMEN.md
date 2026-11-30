# ONG Finder: cómo funciona (Entregable 1)

## Qué hace el proyecto

Integra tres fuentes de datos públicas de entidades sociales, cada una en un formato distinto, en un **almacén de datos único** (PostgreSQL en Neon) con un **esquema global** común.

| Fuente | Fichero | Formato |
|---|---|---|
| Comunitat Valenciana | `data/entidades_CV.csv` | CSV |
| Canarias | `data/datos-abiertos-csv-segundo-trimestre26.json` | JSON |
| Catalunya | `data/Entitats_ONGD_pretty.xml` | XML |

Los datasets completos están en `data/datosCompletos/`. En `data/` están los de la demo, con errores puestos a propósito por el profesor.

## Estructura

```
main.py                         menú + flujo completo (ETL)
src/ongfinder/
  extractors/
    extractor_cv.py             leer_fuente() + mapear() del CSV
    extractor_canarias.py       leer_fuente() + mapear() del JSON
    extractor_cat.py            leer_fuente() + mapear() del XML
    comun.py                    guardar_json(), rutas
  bots/
    bot_general.py              scraping con Selenium: coordenadas y CP
    bot_IA_ambitos.py           IA (Gemini) que asigna el ámbito
  db/
    schema.sql                  esquema global (Provincia, Localidad, Entidad, enum Ámbito)
    repository.py               upsert_records(), vaciar_almacen(), search()
  models.py                     los 12 ámbitos fijos del enunciado
```

## Cómo se ejecuta

```powershell
.venv\Scripts\activate
pip install -r requirements.txt     # solo la primera vez
python main.py
```

Hace falta:

- un `.env` con `DATABASE_URL` y `GEMINI_API_KEY`;
- Firefox instalado, porque el bot lo usa.

## Flujo de una ejecución

```
python main.py → menú (1 CV · 2 Canarias · 3 Cataluña · 4 Todas)
       │
       ├─ init_db()          crea las tablas si no existen
       ├─ vaciar_almacen()   vacía la BD → en Neon solo queda esta ejecución
       │
       └─ por cada fuente elegida (procesar_fuente):
            1. leer_fuente()        WRAPPER: fichero → lista de diccionarios (JSON)
            2. quitar duplicados    registros 100 % idénticos a uno anterior
            3. mapear()             EXTRACTOR: cada registro → esquema global (o None)
            4. asignar_ambitos()    IA: ámbito a los que no lo traen (Cataluña)
            5. filtro "sin ámbito"
            6. completar()          BOT: coordenadas desde la dirección, y CP desde las coordenadas
            7. filtros finales      CP vacío / mal formado / de otra comunidad / no cuadra con la provincia
            8. upsert_records()     carga en la BD
            9. informe              [✓] añadido + reparaciones   /   [✗] rechazado -> motivo
```

También se guardan estos ficheros en `data/extraidos/`:

- `<fuente>_origen.json`: la salida del wrapper.
- `<fuente>.json`: los registros en el esquema global.
- `<fuente>_descartados.json`: los rechazados y su motivo.

## Wrapper y extractor

- **Wrapper, `leer_fuente()`:** solo cambia el formato a JSON (una lista de diccionarios con los campos originales). No limpia ni descarta nada. En esta entrega va **dentro** del extractor.
- **Extractor, `mapear()`:** traduce un registro al esquema global. Limpia los campos, deduce lo que falta si se puede, anota las reparaciones y devuelve `None` si el registro no cabe en el esquema (sin nombre, sin localidad o sin provincia).

## Qué le falta a cada fuente y quién lo completa

| | Ámbito | Provincia | Coordenadas | CP |
|---|---|---|---|---|
| **CV** | `sector` → diccionario | viene | UTM → grados con `pyproj` (si están vacías o fuera de rango, las busca el bot) | **bot** (Nominatim) |
| **Canarias** | `area_nombre`, o `subarea_nombre` si es "Varios" | viene | **bot** (coordenadas-gps.com) | **bot** (Nominatim) |
| **Cataluña** | **IA** (Gemini) a partir del nombre | se deduce del **CP** | **bot** (coordenadas-gps.com) | viene |

## Errores que se tratan (diapositiva 10 del enunciado)

| Tipo | Ejemplo de la demo | Qué se hace |
|---|---|---|
| Duplicados | Accem, Afamca, AMAZAN… | Rechazado: "registro duplicado idéntico" |
| Valores nulos | Entidad sin nombre; `_U` en Canarias | Sin nombre → rechazado. `_U` → vacío (reparado) |
| Formato | `"4333847,00"`; CP `8006` | Coordenadas → las busca el bot (reparado). CP → rechazado |
| Fuera de rango | Coordenadas `9999999` (Donya Rosa) | Se descartan y el bot las busca por la dirección (reparado) |
| Semánticos | Dénia con la provincia València; Quepo con CP de Girona y municipio Barcelona | Rechazado: "CP de X no coincide con la provincia declarada" |
| Texto mal formado | Cataluña: `"SantaColomadeGramenet"` | Se separa por mayúsculas (reparado, con la suposición explicada) |

---

# Preguntas que os puede hacer el profesor, con respuesta

## Arquitectura

**1. ¿Qué diferencia hay entre el wrapper y el extractor?**
El wrapper (`leer_fuente()`) solo convierte el formato de origen (CSV, JSON o XML) a JSON, sin interpretar los datos. El extractor (`mapear()`) aplica el *mapping semántico*: traduce cada campo al esquema global, limpia, repara y descarta lo que no cabe.

**2. ¿Dónde está el wrapper en vuestro código?**
Dentro de cada extractor, en la función `leer_fuente()`, como pide esta primera entrega. En la segunda será un servicio REST aparte; solo cambiará `leer_fuente()`, que hará una petición HTTP a ese servicio, y `mapear()` seguirá igual.

**3. ¿Por qué el bot y la IA se llaman desde `main.py` y no desde el extractor?**
Porque el extractor solo traduce la fuente. Completar datos (coordenadas, CP, ámbito) es un paso común a todas las fuentes, así que hay un único `completar()` para las tres en vez de repetir código. Además, así los extractores se prueban sin red.

**4. ¿Cómo se carga una sola fuente?**
Con el menú de `main.py`. El diccionario `MENU` asocia cada opción a la lista de fuentes que ejecuta, y la opción 4 las ejecuta todas, como el "Seleccionar todas" del formulario de carga del enunciado.

## Mappings

**5. ¿Cómo habéis mapeado el ámbito?**
CV: el campo `sector`, traducido con el diccionario `SECTOR_A_AMBITO`. Canarias: `area_nombre` con `AREA_A_AMBITO` y, si es "Varios", `subarea_nombre` con `SUBAREA_A_AMBITO`. Cataluña no tiene ningún campo de ámbito (todas son ONGD), así que lo asigna una IA a partir del nombre.

**6. ¿De dónde sale la provincia de Cataluña?**
De las dos primeras cifras del CP: `08` Barcelona, `17` Girona, `25` Lleida, `43` Tarragona. Si el CP no empieza por ninguno de esos, no hay provincia y el registro no se puede mapear.

**7. ¿Por qué separáis palabras por mayúsculas en Cataluña?**
El XML viene sin espacios (`SantaColomadeGramenet`). Suponemos que cada mayúscula marca el inicio de una palabra. Tiene un límite que conocemos: las palabras que empiezan en minúscula ("de", "del") se quedan pegadas (`Santa Colomade Gramenet`). Lo indicamos en el informe de reparaciones.

**8. ¿Qué hacéis con los "Varios" de Canarias sin subárea?**
Se descartan con el motivo "sin subámbito", porque no hay ningún dato fiable con el que asignar el ámbito.

## Calidad de datos

**9. Explicadme por qué se leen 12 y se mapean 7.**
De los 12, 2 son duplicados exactos y se quitan antes de mapear. De los 10 que quedan, `mapear()` devuelve `None` en 3 porque no caben en el esquema global (sin nombre, o con un CP del que no se puede sacar la provincia). Cada uno sale en el informe con su motivo.

**10. ¿Cómo detectáis un CP de una provincia incorrecta?**
Cada extractor define `PREFIJO_A_PROVINCIA`. En `main.py`, `motivo_descarte()` comprueba tres cosas: que el CP tenga 5 cifras, que su prefijo sea de la comunidad, y que la provincia que corresponde a ese prefijo **coincida** con la provincia declarada. Si no coincide (Dénia, Quepo), se rechaza indicando las dos provincias.

**11. ¿Qué diferencia hay entre reparar y rechazar?**
Reparamos cuando el valor correcto se puede obtener de forma fiable: `_U` → vacío, coordenadas que faltan o están fuera de rango → scraping, palabras separadas, ámbito por IA. Rechazamos cuando falta algo obligatorio que no se puede deducir, o cuando hay datos contradictorios y no sabemos cuál es el bueno, como un CP que no cuadra con la provincia.

**12. ¿Cómo tratáis los duplicados?**
En dos niveles. Antes de mapear se rechazan los registros 100 % idénticos a uno anterior. En la BD, la clave `UNIQUE (nombre, localidad, ámbito)` hace que una misma entidad no se inserte dos veces: el *upsert* la actualiza.

**13. ¿Qué pasa con unas coordenadas como `9999999`?**
`pyproj` las convierte sin dar error, pero el resultado cae fuera de la Comunitat Valenciana. Comprobamos que estén dentro de un rectángulo de la comunidad (`LAT_MIN…LON_MAX`). Si no lo están, se descartan y el bot las busca a partir de la dirección, y se informa como reparación.

**14. ¿Por qué el CP es TEXT y no un número?**
Porque tiene ceros a la izquierda (`03570`, `08029`). Como número se perderían, que es justo el error del CP `8006` del dataset.

## Bots

**15. ¿Por qué scraping con Selenium y no una API de geocodificación?**
Lo exige el enunciado (los materiales de apoyo son de Selenium) y nos lo indicó el profesor. A cambio es lento, pero en la evaluación el dataset es pequeño.

**16. ¿Por qué primero las coordenadas y después el CP?**
Porque el CP se obtiene a partir de las coordenadas (geocodificación inversa en Nominatim). Si faltan las dos cosas, primero hay que tener las coordenadas.

**17. ¿Por qué en CV solo se ve una página con JSON y en Cataluña la web con el buscador?**
A CV solo le falta el CP, que se saca abriendo en Firefox la URL de Nominatim; esa URL devuelve un JSON y el bot lee el texto de la página. A Cataluña solo le faltan las coordenadas, que se buscan escribiendo la dirección en el formulario de coordenadas-gps.com. Canarias necesita las dos cosas.

**18. ¿Qué pasa si una web no responde?**
Se muestra un `AVISO`, el dato se queda vacío y el programa sigue. Si lo que falta es el CP, el registro se rechaza con el motivo "sin código postal". Firefox se cierra siempre al final, gracias al `finally: cerrar_bot()`.

**19. ¿Cómo convertís las coordenadas de CV?**
El CSV las trae en UTM (EPSG:25830, en metros). Con `pyproj` las pasamos a latitud y longitud (EPSG:4326). Es una transformación matemática exacta: no hay que buscar nada, así que se hace en local. El scraping solo se usa cuando el dato falta. *(Confirmad con el profesor que vale; en el diagrama aparece un "Conversor de coordenadas".)*

## IA

**20. ¿Cómo funciona el bot de IA?**
Para cada registro sin ámbito, envía a la API de Gemini el nombre, la naturaleza y la web, junto con la lista de los 12 ámbitos, y le pide que responda solo con una clave o con `NINGUNO`. La respuesta se valida contra `AMBITOS`: si no es una clave válida, el registro se queda sin ámbito y se descarta.

**21. ¿Y si la IA se equivoca o la API falla?**
La respuesta nunca se usa sin validar. Los errores temporales (429, 503) se reintentan, y los errores de clave o de modelo detienen la clasificación sin parar el programa. Cada ámbito asignado aparece en el informe como "asignado por IA", así que es trazable.

## Base de datos

**22. ¿Cómo es el esquema?**
`provincia` 1 — N `localidad` 1 — N `entidad`. `ambito` es un `ENUM` con los 12 valores del enunciado y los códigos son `SERIAL`, que asigna la BD.

**23. ¿Por qué la clave única de entidad incluye el ámbito?**
Porque un mismo centro puede figurar en varios ámbitos. Con `(nombre, localidad, ámbito)` se permite eso y se evitan los duplicados reales.

**24. ¿Por qué se vacía la BD antes de cada ejecución?**
Para que en Neon solo aparezca lo que ha cargado esa ejecución, y se pueda comprobar fuente a fuente. `vaciar_almacen()` hace `TRUNCATE` de las tres tablas y reinicia los códigos. Es lo mismo que el botón "Borrar almacén de datos" del formulario de carga del enunciado.

---

## Para preparar antes de la demo

- Tened confirmado con el profesor que vale convertir las coordenadas de CV en local con `pyproj` (pregunta 19).
- Tened confirmado que abrir la URL de Nominatim con Selenium cuenta como scraping.
- Sabed explicar en voz alta un registro reparado y uno rechazado de cada comunidad.
