# Cambios sin commit en `main2`: corrección de la Entrega 1 y Parte II

Este documento recoge **todos los cambios que hay en la rama `main2` sin commitear** (los de las sesiones del 9/12/2026). Para cada cambio explica qué se ha tocado, por qué y cómo funciona ahora la aplicación.

Ver el diff exacto: `git diff HEAD` (16 ficheros, unas 790 líneas añadidas y 260 quitadas).

**Origen de los cambios:**
- La **calificación de la Entrega 1** (nota 8,2: BD 10, CV 9,5, CAN 7,5, CAT 7). La carga se vuelve a evaluar en la entrega final con datasets nuevos y la misma rúbrica, así que interesa corregir todo lo que restó.
- El **enunciado de la Parte II**: 5 APIs documentadas (búsqueda, carga y 3 wrappers), formulario de búsqueda con mapa, formulario de carga y despliegue completo en la VM.
- Los **errores que salieron al probar la carga completa** de punta a punta.

Los códigos entre paréntesis (G3, CV4, CAT6…) son los de la rúbrica del PDF de calificación.

---

## Índice

1. [Cómo funciona ahora todo](#1-cómo-funciona-ahora-todo)
2. [Cambios en la Comunitat Valenciana](#2-comunitat-valenciana-extractor_cvpy)
3. [Cambios en Canarias](#3-canarias-extractor_canariaspy-y-wrapper_canpy)
4. [Cambios en Cataluña](#4-cataluña-extractor_catpy)
5. [Cambios comunes de la carga](#5-cambios-comunes-de-la-carga-serviciopy-comunpy)
6. [Cambios en el bot de scraping](#6-bot-de-scraping-bot_generalpy)
7. [Cambios en el bot de IA](#7-bot-de-ia-bot_ia_ambitospy)
8. [Cambios en BD y APIs](#8-bd-y-apis)
9. [El nuevo `main.py`](#9-el-nuevo-mainpy)
10. [Configuración, README y script de Windows](#10-configuración-readme-y-script-de-windows)
11. [Resultados de las pruebas](#11-resultados-de-las-pruebas)
12. [Limitaciones conocidas](#12-limitaciones-conocidas)
13. [Para la defensa](#13-para-la-defensa)

---

## 1. Cómo funciona ahora todo

### 1.1 Arquitectura (la del enunciado)

```
 Front-end (puerto 8080)
   busqueda.html ──JSON──► API de búsqueda (8000) ──► Almacén (PostgreSQL en Neon)
   carga.html    ──JSON──► API de carga    (8010) ──► Almacén
                                  │
                                  ├─HTTP/JSON─► Wrapper CV  (8001)  ← entidades_CV.csv
                                  ├─HTTP/JSON─► Wrapper CAT (8002)  ← Entitats_ONGD_pretty.xml
                                  └─HTTP/JSON─► Wrapper CAN (8003)  ← datos-abiertos-...json
```

- Los **wrappers** solo leen su fichero y lo devuelven en JSON **sin transformar nada**.
- La **API de carga** es la única que habla con los wrappers: pasa cada registro por su extractor, la IA y el bot, y guarda el resultado.
- La **API de búsqueda** solo lee la BD.
- El **mapa** (Leaflet) es cliente de la API de búsqueda, como pide el enunciado.

**Cambio respecto a antes:** Canarias ya se pide a su wrapper igual que las otras dos fuentes (antes tenía una URL mal puesta). Las tres fuentes siguen ahora el mismo camino.

### 1.2 Flujo de una carga (`carga/servicio.py → procesar_fuente`)

Para cada fuente, en este orden:

| Paso | Qué hace | Rechazo posible |
|---|---|---|
| 1. Wrapper | `extractor.leer_fuente()` pide `GET /entidades` al wrapper | Error de la fuente si no responde |
| 2. Duplicados idénticos | Filas 100 % iguales a una anterior | "registro duplicado idéntico" |
| 3. Mapeo | `extractor.mapear()` pasa al esquema global y **repara** lo que se puede (provincia, CP, coordenadas, nombres…) | Sin nombre, sin localidad, sin provincia… |
| 4. IA | `asignar_ambitos()` pone el ámbito a los que no lo traen | "sin ámbito" si la IA no puede |
| 5. Misma entidad (**nuevo**) | Filas distintas que son la misma entidad en el esquema global | "registro duplicado: misma entidad…" |
| 6. Bot (Selenium) | Coordenadas desde la dirección y CP desde las coordenadas | — |
| 7. Filtro final | Coordenadas obligatorias y dentro de la provincia, CP válido y coherente; comprobación propia de la fuente (**nueva** en CAT) | Motivo concreto |
| 8. BD | `upsert_records()` en provincia / localidad / entidad | — |

Cada registro acaba como "añadido" (con la lista de reparaciones) o "rechazado" (con su motivo), en el orden de la fuente. Ese informe sirve para tres cosas:
- la API de carga lo devuelve y `carga.html` lo pinta;
- `main.py --entrega` lo escribe en `entrega1/Informe_XXX.txt`;
- `main.py --entrega` lo usa para generar `entrega1/Datos_XXX.txt`.

### 1.3 Regla general de los rechazos

Siguiendo la rúbrica (R4, R5, G3, G16):
- Solo se rechaza por **nombre** o por un **criterio de búsqueda** que no se pueda conseguir: CP, localidad, provincia, ámbito o coordenadas. Rechazar por eso es correcto (R5).
- **Nunca** se carga un registro con un criterio de búsqueda vacío (G16).
- **Nunca** se rechaza por campos que no son de búsqueda (contacto, URL, descripción…), porque eso es rechazar de más (G3).
- Todo lo que se corrige se informa como **reparación**, con el error y la acción (G6, G7).

---

## 2. Comunitat Valenciana (`extractor_cv.py`)

### 2.1 Provincia a partir del código INE (CV4, G3 −0,5)
- **Antes:** se usaba el campo `provincia` tal cual. T.A.P.I.S. Dénia venía como `València/Valencia` con código INE `03063`, que es de Alicante. Al sacar su CP (03749) no cuadraba con la provincia y se **rechazaba**.
- **Ahora:** `provincia_por_ine()` toma la provincia de los 2 primeros dígitos de `cod_ine_mun` (03 Alicante, 12 Castellón, 46 Valencia). Si no coincide con la declarada, manda el INE y se informa: `provincia 'València/Valencia' incoherente con el código INE 03063 -> Alacant/Alicante`.
- **Por qué:** era un registro reparable que se rechazaba.

### 2.2 Coma decimal en las coordenadas UTM (CV3)
- **Antes:** `float("4333847,00")` fallaba, se descartaban las coordenadas de Bicorp y se buscaban por dirección (salían aproximadas).
- **Ahora:** `_numero()` cambia la coma por punto. Se informa: `y_25830 con coma decimal ('4333847,00') -> 4333847`.
- **Por qué:** la reparación correcta es convertir el número. Además, el informe debe recoger el error concreto (G6).

### 2.3 Coordenada vacía: se toma del WKT (CV6)
- **Antes:** a Ciudad de la Esperanza le faltaba `y_25830`, se geocodificaba por dirección y salía a 3–4 km del sitio real.
- **Ahora:** `_coordenadas_utm()` lee la columna `WKT` (`POINT (x y)`) cuando falta `x` o `y`. Se informa: `y_25830 vacío o no numérico ('') -> 4369513 tomado del WKT`.
- **Por qué:** el dato exacto está en la propia fuente.

### 2.4 El contacto ya no es obligatorio (G3)
- **Antes:** se rechazaba cualquier registro sin teléfono ni email.
- **Ahora:** el contacto se une con ` // ` saltando los vacíos, y su ausencia no es motivo de rechazo.
- **Por qué:** no es criterio de búsqueda. Con los datasets de prueba no pasaba, pero con los nuevos podría.

### 2.5 La conversión UTM → grados ya no se informa como reparación (G7)
- **Antes:** todos los registros salían como "reparados" por "coordenadas UTM convertidas a grados".
- **Ahora:** la conversión se hace en silencio. Solo se informa un error real: coma decimal, valor vacío o coordenadas fuera de rango (Donya Rosa, `9999999`).
- **Por qué:** convertir coordenadas es la transformación normal, no la corrección de un error. Informarlo como reparación confunde.

### 2.6 Provincia vacía
Si el campo `provincia` viene vacío pero hay código INE, ya no se rechaza: se usa el INE.

---

## 3. Canarias (`extractor_canarias.py` y `wrapper_can.py`)

### 3.1 Lectura a través del wrapper (arquitectura)
- **Antes:** `servicio.py` pedía los datos a `http://127.0.0.1:8001/ongs`. El 8001 es el puerto del wrapper de la CV y `/ongs` no existe, así que **la carga de Canarias desde la API no funcionaba**.
- **Ahora:** `extractor_canarias.leer_fuente()` pide `GET {WRAPPER_CAN_URL}/entidades`, igual que CV y CAT. La URL sale de `config.py` (por defecto `http://localhost:8003`).

### 3.2 Provincia decidida por mayoría (CAN4, CAN5, G3 ×2)
- **Antes:** si `direccion_provincia_nombre` venía vacía, `_U` o `Desconocida`, se rechazaba por "sin provincia". Así cayeron Viñátigos Centenarios y Senegaleses Diapo.
- **Ahora:** `getProvincia()` mira tres pistas:
  1. el campo provincia (nombre, o id 35/38);
  2. la isla (TF, LP, GO, HI → Santa Cruz de Tenerife; GC, LA, FU → Las Palmas);
  3. el prefijo del código de municipio.

  Gana la provincia en la que coinciden al menos dos. Si no hay mayoría, manda el campo provincia.
- Se informa: `provincia 'Desconocida' no válida o incoherente -> Santa Cruz de Tenerife (deducida de la isla y del código de municipio)`.

### 3.3 Código de municipio incoherente (CAN6, −0,5)
- **Antes:** ASMITE traía el municipio `35030` (prefijo de Las Palmas) en Santa Cruz de Tenerife. Se cargaba bien por casualidad (se usa el nombre), pero el error **no se detectaba**.
- **Ahora:** se informa `código de municipio 35030 incoherente con la provincia Santa Cruz de Tenerife (su prefijo es de Las Palmas): se toma la localidad por su nombre`.

### 3.4 Provincia de fuera de Canarias (G7)
Si la provincia declarada no es canaria (en el dataset completo aparece Madrid), se rechaza con un motivo claro: `provincia de fuera de Canarias (Madrid)`. Antes caía más tarde con un motivo confuso.

### 3.5 "Varios" sin subárea ya no se rechaza (G3 ×2)
- **Antes:** área `Varios` sin subárea conocida → "sin subámbito". Así cayeron Activ@ Drago y Flujos Migratorios.
- **Ahora:** `getAmbito()` devuelve `None` y el **bot de IA** asigna el ámbito por el nombre, igual que en Cataluña. Solo se rechaza si la IA tampoco puede (R5).
- **Por qué:** la subárea no es criterio de búsqueda.

### 3.6 Artículo de la localidad (G10)
`Laguna (La)` → `La Laguna`, `Matanza de Acentejo (La)` → `La Matanza de Acentejo`, `Palmas de Gran Canaria (Las)` → `Las Palmas de Gran Canaria`. Es como aparece en el resultado esperado, evita localidades duplicadas escritas de dos formas y mejora la búsqueda del scraper. Lo hace `articulo_delante()`, en `comun.py`.

### 3.7 Valores de relleno (G8)
`limpiar()` convierte `_U`, `Desconocido` y `Desconocida` en vacío. Ahora también acepta números (por si un dataset nuevo trae `38` en vez de `"38"`) sin romperse.

### 3.8 Wrapper de Canarias documentado y con control de errores
- **Antes:** si el fichero no existía, devolvía un error 500 sin explicación, y en `/docs` no había descripción ni ejemplo.
- **Ahora:** igual que los wrappers de CV y CAT: título, versión, descripción, ejemplo de respuesta (un registro real) y **503 con mensaje** si no puede leer el fichero.
- **Por qué:** el enunciado pide las 5 APIs "con su correspondiente documentación".

---

## 4. Cataluña (`extractor_cat.py`)

### 4.1 La provincia sale del municipio, no del CP (CAT6, G1 −1, G10 −1)
- **Antes:** la provincia salía del prefijo del CP. Quepo traía CP `17012` (Girona) con municipio Barcelona, así que se cargó **"Barcelona" en la provincia de Girona**. Eso creó además una localidad "Barcelona" duplicada.
- **Ahora:** `_referencia_municipios()` lee el XML completo (`data/datosCompletos/Entitats_ONGD_pretty.xml`) y, para cada municipio, vota la provincia por mayoría de los prefijos de CP. La provincia sale de esa tabla. Solo si el municipio no está en la tabla se usa el CP.
- **Por qué:** el XML no trae provincia, y el CP del propio registro puede estar mal.

### 4.2 CP incoherente o no válido: se obtiene por scraping (CAT5, CAT6)
`provincia_y_cp()`:
- CP de otra provincia que el municipio (Quepo 17012) → se vacía y lo saca el bot.
- CP no catalán (ADESOX 99033) → igual.
- Se informa, por ejemplo: `código postal 17012 es de Girona, pero el municipio es de Barcelona -> provincia Barcelona; el CP se obtendrá por scraping a partir de la dirección`.

### 4.3 CP de 4 cifras (CAT4, G3 −0,5)
- **Antes:** Matres Mundi (`8006`) se rechazaba por "código postal mal formado".
- **Ahora:** `normalizar_cp()` añade el 0 inicial (`8006` → `08006`) y lo informa.

### 4.4 Nombres de localidad bien reconstruidos (G15 −0,5)
- **Antes:** `separar_palabras()` solo metía un espacio antes de cada mayúscula. Salían `Santa Colomade Gramenet` y `Hospitaletde Llobregat(L')`.
- **Ahora:** `nombre_municipio()` hace tres cosas:
  1. separa por mayúsculas;
  2. separa las partículas pegadas (`de`, `del`, `dels`, `de la`, `les`, `i`, `i la`, `d'`);
  3. pone el artículo delante.
- Ejemplos: `SantaColomadeGramenet` → `Santa Coloma de Gramenet`; `HospitaletdeLlobregat(L')` → `L'Hospitalet de Llobregat`; `Armentera(L')` → `L'Armentera`.

### 4.5 Direcciones reconstruidas (**nuevo**, evita G2 −0,75)
- **Problema detectado al probar:** con la dirección pegada (`Av Rasosde Peguera,67baixos1`), el buscador solo encontraba "Barcelona" y devolvía el **centro de la ciudad**. ADESOX y Quepo salían los dos con CP 08011, en vez de 08033 y 08012.
- **Ahora:** `limpiar_direccion()`:
  - separa las partículas: `Rasosde` → `Rasos de`, `Travesserade` → `Travessera de`;
  - mete espacios entre letras y números: `67baixos1` → `67 baixos 1`, `Martí19` → `Martí 19`;
  - pone un espacio después de cada coma;
  - separa la "i" de los nombres compuestos, solo si detrás viene otro nombre en mayúscula: `Costai Cuxart` → `Costa i Cuxart`, `Aguilerai Martí` → `Aguilera i Martí`;
  - no parte palabras que acaban en "de" sin ser partícula (`Alcalde`, `Conde`…).
- **Resultado:** ADESOX sale con **08033** (el esperado). Matres Mundi, Pirineus 52 y Costa i Cuxart salen en su calle real.

### 4.6 CP obtenido de otro municipio (**nuevo**, evita G2 −0,75)
- **Problema detectado al probar:** "Carrer Llibertat, 47" existe también en **Terrassa**, y el buscador manda allí a Quepo (CP 08226) aunque se le diga Barcelona.
- **Ahora:** la misma tabla del XML completo guarda los **3 primeros dígitos habituales de los CP** de cada municipio (Barcelona → `080`):
  - solo cuentan los que suponen al menos el 25 % de sus registros, porque el fichero tiene algún CP mal puesto;
  - solo se aplica a municipios con 3 registros o más.

  `motivo_descarte_completado()` comprueba, después del bot, que el CP obtenido por scraping encaja. Si no encaja, rechaza con motivo: `el código postal obtenido por scraping (08226) no es de Barcelona: la dirección no se ha podido localizar con seguridad`.
- **Por qué:** para CAT6 la rúbrica dice "corregirlo (08012) **o rechazarlo con motivo** son válidos". Cargarlo con un CP de Terrassa sería G2.

### 4.7 Robustez
`getContacto()` y la dirección usan `.get()`, así que si un dataset nuevo no trae alguna etiqueta del XML ya no se rompe con `KeyError`.

---

## 5. Cambios comunes de la carga (`servicio.py`, `comun.py`)

### 5.1 Rechazo si no hay coordenadas (G16)
- **Antes:** si el scraper no conseguía coordenadas, el registro **entraba en la BD con latitud y longitud vacías**.
- **Ahora:** se rechaza: `sin coordenadas (no se pudieron obtener a partir de la dirección)`.

### 5.2 Coordenadas fuera de la provincia (G1/G15)
`coordenadas_en_provincia()` (en `comun.py`) comprueba que el punto cae dentro de un rectángulo aproximado de su provincia (las 9 provincias de las tres comunidades). Si no cae dentro, se rechaza con el motivo y las coordenadas. Sirve para cuando el scraper devuelve un punto de otra zona.

### 5.3 Misma entidad en filas distintas (**nuevo**, evita G12 −1)
- **Problema detectado al revisar los datasets completos:** 19 filas de la CV y 27 de Canarias no son idénticas (cambia el id, el tipo de centro o la subárea), pero en el esquema global son **la misma entidad** (mismo nombre, localidad y ámbito). La BD solo guardaba una, porque tiene una restricción `UNIQUE`, pero el informe las daba todas como "añadidas". Así los recuentos del informe **no cuadraban con el volcado**.
- **Ahora:** `separar_misma_entidad()` (paso 5 del flujo) se queda con la primera y rechaza las demás con `registro duplicado: misma entidad (nombre, localidad y ámbito) que otro registro anterior de la fuente`. Además ahorra el scraping repetido.

### 5.4 Comprobación propia de cada fuente
`motivo_descarte()` llama, al final, a `extractor.motivo_descarte_completado(registro)` si el extractor la tiene (de momento solo Cataluña, ver 4.6). Así cada fuente puede añadir comprobaciones sin tocar el código común.

### 5.5 Mensaje de CP más claro (G7)
`sin código postal` → `sin código postal (no se pudo obtener por scraping)`.

### 5.6 Campos de trabajo que no van a la BD ni a los JSON
`municipi_origen` y `cp_por_scraping` se añaden a `SOLO_TERMINAL` en `comun.py`. Solo sirven para las comprobaciones y no se escriben en `data/extraidos/`.

---

## 6. Bot de scraping (`bot_general.py`)

El scraping sigue siendo con **Selenium sobre coordenadas-gps.com**, como pide el enunciado: sin scraper de Selenium la penalización es de −4.

### 6.1 El CP se añade a la búsqueda de coordenadas
Si el registro ya tiene CP (Cataluña), se busca `dirección, CP localidad, provincia, España`. Sale más preciso.

### 6.2 Solo "calle, número" (**nuevo**)
`_direccion_para_buscar()` quita piso, puerta, local… antes de buscar: `Calle Juan Rejon, 141, 3º B` → `Calle Juan Rejon, 141`. Con esos datos de más, el buscador a veces solo encontraba la ciudad. Si la dirección no tiene la forma "…, número" (`Carretera Plá de Quart, Km 3`), se deja igual.

### 6.3 Sin provincia repetida (**nuevo**)
"Barcelona, Barcelona" confunde al buscador, así que la provincia solo se añade si se llama distinto que la localidad.

### 6.4 CP de respaldo (**nuevo**, evita G3 −0,5)
- **Problema detectado al probar:** las coordenadas de Ciudad de la Esperanza (sacadas del WKT) caen en una carretera. Para ese punto la web devuelve `Aldaia, Comunidad Valenciana, España`, **sin CP**, y el registro se rechazaba.
- **Ahora:** si las coordenadas no dan CP, `_cp_de_respaldo()` busca la **dirección** y, si tampoco, la **localidad**, y toma el CP de ese punto. **Las coordenadas del registro no se cambian**: el otro punto solo se usa para sacar el CP.
- Se informa el origen: `sin código postal -> 46960 obtenido por scraping a partir de la dirección`.

---

## 7. Bot de IA (`bot_IA_ambitos.py`)

### 7.1 Siempre el ámbito más parecido (**nuevo**)
- **Problema detectado al probar:** Gemini respondía `NINGUNO` para Ongai (plataforma por la democracia en Guinea Ecuatorial), y el registro se rechazaba.
- **Ahora:** el prompt pide el ámbito **que más se parezca** aunque no encaje del todo, y `NINGUNO` solo si el nombre no da ninguna pista.
- **Sigue igual:** si la respuesta no es una clave del enum, el registro se queda sin ámbito y se rechaza ("sin ámbito", válido por R5). La IA **nunca** puede meter un valor inventado en la BD.

---

## 8. BD y APIs

### 8.1 `db/connection.py`: candado en `init_db()` (**corrige un deadlock**)
- **Problema:** las dos APIs crean las tablas al arrancar. Como `main.py` las arranca a la vez, las dos ejecutaban `schema.sql` en paralelo. El `ALTER TABLE entidad …` bloquea la tabla, las dos transacciones se esperaban entre sí y PostgreSQL cancelaba una: `DeadlockDetected`, y la API de búsqueda se cerraba.
- **Ahora:** `init_db()` toma primero un *advisory lock* de PostgreSQL (`pg_advisory_xact_lock`). Si dos procesos la ejecutan a la vez, el segundo espera a que termine el primero. El candado se suelta solo al acabar la transacción.
- Probado ejecutando `init_db()` 4 veces en paralelo, 3 rondas, sin fallos.

### 8.2 API de búsqueda (`api_busqueda.py`)
- Crea las tablas al arrancar (`lifespan`), como la de carga. Antes daba **error 500** con una BD recién creada, porque las tablas no existían.
- Se añade `version="1.0.0"` a su documentación.

### 8.3 API de carga (`api_carga.py`)
El ejemplo de `/docs` mostraba un rechazo "sin datos de contacto", que ya no existe (ver 2.4). Ahora muestra uno real: un duplicado idéntico.

---

## 9. El nuevo `main.py`

### 9.1 Antes
`main.py` solo tenía el menú de consola de la Entrega 1. Había que arrancar los wrappers a mano en otras terminales, y el README decía que CV y CAT no los necesitaban, lo cual ya no era cierto.

### 9.2 Ahora: `python main.py` arranca la aplicación completa

| Servicio | Puerto | URL |
|---|---|---|
| API de búsqueda | 8000 | http://localhost:8000/docs |
| Wrapper CV | 8001 | http://localhost:8001/docs |
| Wrapper CAT | 8002 | http://localhost:8002/docs |
| Wrapper CAN | 8003 | http://localhost:8003/docs |
| API de carga | 8010 | http://localhost:8010/docs |
| Front-end | 8080 | http://localhost:8080/busqueda.html y /carga.html |

Pasos que sigue:
1. **Comprueba `.env`.** Sin `DATABASE_URL` se para con un mensaje claro. Sin `GEMINI_API_KEY` avisa de que los registros sin ámbito se rechazarán.
2. **Comprueba que los 6 puertos están libres.** Si alguno está ocupado, dice cuál y por quién ("una copia anterior de ONG Finder" u "otro programa") y no arranca nada. Una copia anterior no se reutiliza a propósito: estaría sirviendo el código viejo.
3. **Lanza cada servicio en su propio proceso.** Usa el mismo Python que ejecuta `main.py` (el del `.venv`): `uvicorn` para las APIs y `http.server` para el front-end.
4. **Espera a que todos respondan** (máximo 60 s). Si alguno se cierra al arrancar, para el resto y dice cuál falló.
5. Muestra las URLs y **abre el navegador** en `busqueda.html`.
6. **Vigila los procesos:** si uno se cae, avisa y para todo.
7. **Ctrl+C** (o `kill`, por SIGTERM) para todos los servicios lanzados.

Opciones:
- `--host 0.0.0.0`: para la **máquina virtual** de la demo. Acepta conexiones de otros equipos. El front-end llama a las APIs en la misma IP desde la que se abre la página (`frontend/js/config.js`), así que no hay que tocar nada.
- `--sin-navegador`: no abre el navegador.

### 9.3 `python main.py --entrega`: el menú de la Entrega 1
Hace lo mismo que el antiguo `main.py`, pero **arranca los wrappers él solo** (ahora las tres fuentes se leen a través de ellos):
1. Arranca los 3 wrappers.
2. Pregunta la fuente (1 CV, 2 Canarias, 3 Cataluña, 4 Todas).
3. **Vacía la BD** y carga.
4. Con una sola fuente genera `entrega1/Informe_XXX.txt` y `entrega1/Datos_XXX.txt`.
5. Cierra Firefox y los wrappers al terminar, también con Ctrl+C.

---

## 10. Configuración, README y script de Windows

- **`config.py`:**
  - Nueva `WRAPPER_CAN_URL`.
  - Fuera `EJEMPLOS_DIR`, `AI_PROVIDER` y `ANTHROPIC_API_KEY`: no se usaban, el bot de IA usa Gemini.
- **`.env.example`:** ahora pide `GEMINI_API_KEY` (opcional `GEMINI_MODEL`) y las tres URLs de wrappers. Antes pedía una clave de Anthropic que no se usaba.
- **`README.md`:** reescrito con la tabla de servicios, cómo arrancar (`python main.py`, `--host 0.0.0.0`, `--entrega`) y que hace falta Firefox para el bot.
- **`scripts/arrancar.ps1`:** antes abría 6 ventanas de PowerShell. Ahora solo llama a `main.py` con el Python del `.venv` y le pasa los parámetros (`.\scripts\arrancar.ps1 --host 0.0.0.0`). Así solo hay una forma de arrancar el proyecto.

---

## 11. Resultados de las pruebas

### 11.1 Carga completa de punta a punta
Probada a través de la API de carga, con los datasets de prueba de 12 registros por fuente:

| Fuente | Entrega 1 | Ahora | Esperado (PDF) |
|---|---|---|---|
| CV | 9 cargados, Dénia rechazado | **10 cargados**, 2 duplicados | 10 |
| CAN | 5 cargados | **9 cargados**, 2 duplicados, 1 sin nombre | 9 |
| CAT | 6 cargados, Quepo en Girona, localidades corruptas | **8 cargados**, Quepo rechazado con motivo, 2 duplicados, 1 sin nombre | 9, u 8 si se rechaza Quepo con motivo (válido) |

Detalle de lo que se repara en cada caso esperado:
- **CV:** Bicorp (coma decimal), Dénia (provincia por INE), Donya Rosa (coordenadas `9999999` → geocodificadas) y Ciudad de la Esperanza (y del WKT, CP de respaldo 46960).
- **CAN:** Viñátigos y Senegaleses (provincia por mayoría); Activ@ Drago, Senegaleses y Flujos Migratorios (ámbito por IA); ASMITE (municipio incoherente detectado).
- **CAT:**
  - Matres Mundi: `8006` → `08006`.
  - ADESOX: `99033` → **08033** por scraping.
  - Ongai: ámbito por IA.
  - Localidades: `Santa Coloma de Gramenet`, `L'Hospitalet de Llobregat` y `L'Armentera`, sin duplicados.

### 11.2 Otras pruebas
- Los extractores se han pasado por los **datasets completos** (1697 CV, 810 CAN, 765 CAT) sin ninguna excepción.
- `main.py`: arranque de los 6 servicios, respuesta de todos los endpoints, documentación `/docs` de las 5 APIs, parada con Ctrl+C y con SIGTERM sin dejar procesos sueltos, detección de puertos ocupados, y modo `--entrega` hasta el menú.
- `init_db()` en paralelo sin deadlock (ver 8.1).

---

## 12. Limitaciones conocidas

- **El scraper depende de una web externa** (coordenadas-gps.com): las coordenadas pueden variar un poco entre ejecuciones, y si la web cambia su HTML el bot dejará de funcionar.
- **Kemonik** ("Carrer Josep Aguilera i Martí 19") sale en el centro de Girona: el buscador no encuentra esa calle. Queda dentro de su municipio y su CP viene de la fuente.
- **Quepo** se rechaza en vez de repararse, porque el buscador lo manda a Terrassa. Es válido según la rúbrica, pero si se quisiera cargar haría falta otro geocodificador.
- La comprobación de CP por municipio (4.6) solo existe para Cataluña, porque es la única fuente con un fichero de referencia que trae CP.
- `main.py --entrega` **vacía la BD compartida** de Neon antes de cargar: cuidado si alguien la está usando.

---

## 13. Para la defensa

La rúbrica penaliza no entender la solución (−3), el uso no consciente de la IA (−6) y no usar scraper de Selenium (−4). Conviene saber explicar:

- **Qué se le pregunta a Gemini** (nombre, naturaleza y web, más la lista de ámbitos del enum), por qué se usa (Cataluña no trae ámbito y algunos "Varios" de Canarias tampoco) y qué pasa si responde algo raro: se queda sin ámbito y se rechaza; nunca entra un valor inventado.
- **Cómo funciona el scraper:** abre coordenadas-gps.com con Selenium/Firefox, escribe la dirección, pulsa el botón y lee latitud y longitud. Para el CP escribe las coordenadas, pulsa "Obtener Dirección" y saca el número de 5 cifras.
- **Por qué la provincia de Cataluña sale del municipio** y no del CP, y cómo se construye la tabla municipio → provincia y CP habituales a partir del XML completo.
- **Por qué la provincia de Canarias se decide por mayoría** de tres pistas.
- **La diferencia entre "duplicado idéntico" y "misma entidad"**, y por qué la segunda es necesaria para que el informe cuadre con el volcado.
- **Por qué `init_db()` lleva un candado** (el deadlock al arrancar las dos APIs a la vez).
