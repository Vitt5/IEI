# Guía: extractores

## Qué hay que hacer

Tenemos 3 fuentes de datos, cada una en un formato distinto:

| Fuente               | Fichero (en `data/`)                          | Formato |
|----------------------|-----------------------------------------------|---------|
| Comunitat Valenciana | `entidades_CV.csv`                            | CSV     |
| Canarias             | `datos-abiertos-csv-segundo-trimestre26.json` | JSON    |
| Catalunya            | `Entitats_ONGD_pretty.xml`                    | XML     |

Hay que hacer **un extractor por fuente**. Cada extractor tiene dos funciones:

1. **`leer_fuente()`: la parte del wrapper.** Lee el fichero y devuelve una **lista de diccionarios**,
   un diccionario por registro, con los mismos campos que tiene el fichero. No cambia nada, solo
   pasa el formato a JSON.
2. **`mapear(registro)`: el mapping.** Recibe uno de esos diccionarios y devuelve otro con los
   campos del **esquema global**. Devuelve `None` si el registro no sirve (por ejemplo, si no tiene nombre).

```
fichero CSV/JSON/XML ──leer_fuente()──► lista de dicts ──mapear()──► registros del esquema global
```

## Cómo se prueba

```bash
python3 main.py
```

Ejecuta los 3 extractores y guarda los resultados en `data/extraidos/`:
- `cv_origen.json`: lo que devuelve `leer_fuente()`. Ábrelo para comprobar el paso 1.
- `cv.json`: lo que devuelve `mapear()`. Ábrelo para comprobar el paso 2.

Al principio todo sale con `0 leídos`, porque las funciones están vacías.

## Estructura

```
main.py                         ejecuta los 3 extractores
data/                           ficheros de las fuentes (no se tocan)
src/ongfinder/
  extractors/
    comun.py                    CAMPOS del esquema global y guardar_json()
    extractor_cv.py             ← TODO
    extractor_canarias.py       ← TODO
    extractor_cat.py            ← TODO
  models.py                     AMBITOS: valores válidos del campo "ambito"
  config.py, db/                base de datos (NO TOCAR)
```

---

## Paso 1: `leer_fuente()`

Solo se usa la librería estándar de Python. No hay que instalar nada.

**CSV**, con el módulo `csv`:
```python
import csv
with open(ORIGEN, encoding="utf-8-sig", newline="") as f:
    return list(csv.DictReader(f))
```
`utf-8-sig` quita un carácter invisible que hay al principio del fichero.

**JSON**, con el módulo `json`. El fichero ya es una lista de diccionarios:
```python
import json
with open(ORIGEN, encoding="utf-8") as f:
    return json.load(f)
```

**XML**, con el módulo `xml.etree.ElementTree`. Cada `<entitat>` es un registro y cada etiqueta
hija es un campo:
```python
import xml.etree.ElementTree as ET
raiz = ET.parse(ORIGEN).getroot()
return [{hijo.tag: (hijo.text or "") for hijo in entitat} for entitat in raiz]
```

Cuando los tres `*_origen.json` tengan datos, el paso 1 está hecho.

---

## Paso 2: `mapear(registro)`

Tiene que devolver un diccionario con **estas claves exactas** (están en `comun.CAMPOS`):

```python
{
    "nombre": "...", "ambito": "...", "direccion": "...", "codigo_postal": "...",
    "longitud": None, "latitud": None, "descripcion": "...", "contacto": "...",
    "url": "...", "localidad": "...", "provincia": "...",
}
```

- Si un campo no existe en la fuente, se pone `""`. En `longitud` y `latitud` se pone `None`.
- `ambito` tiene que ser uno de los valores de `AMBITOS` en `models.py` (`"MAYORES"`, `"MUJER"`...).
  Si no se puede asignar ninguno, devuelve `None`.
- Si falta `nombre`, `localidad` o `provincia`, devuelve `None`, porque la BD los exige.

### Comunitat Valenciana (CSV)

| Global          | Columna del CSV                                                   |
|-----------------|-------------------------------------------------------------------|
| `nombre`        | `nombre`                                                          |
| `ambito`        | `sector` (traducir con un diccionario, ver abajo)                 |
| `direccion`     | `domici`                                                          |
| `codigo_postal` | no hay → `""`                                                     |
| `latitud`, `longitud` | `x_25830`, `y_25830` están en coordenadas UTM, no en grados. Para empezar, poned `None` |
| `descripcion`   | `clasificacion`                                                   |
| `contacto`      | `telefono` y `email`                                              |
| `url`           | no hay → `""`                                                     |
| `localidad`     | `municipio`                                                       |
| `provincia`     | `provincia`                                                       |

```python
SECTOR_A_AMBITO = {
    "PERSONAS MAYORES": "MAYORES",
    "PERSONAS CON DISCAPACIDAD": "DISCAPACIDAD",
    "PERSONAS CON ENFERMEDAD MENTAL": "SALUD_MENTAL",
    "INFANCIA": "INFANCIA_Y_JUVENTUD",
    "MUJERES": "MUJER",
    "PERSONAS MIGRANTES": "MIGRACION",
    "POBLACIÓN EN GENERAL Y COLECTIVOS SOCIALMENTE DESFAVORECIDOS": "INCLUSION_SOCIAL",
}
ambito = SECTOR_A_AMBITO.get(registro["sector"])   # None si no está
```

### Canarias (JSON)

| Global          | Campo del JSON                                                    |
|-----------------|-------------------------------------------------------------------|
| `nombre`        | `denominacion`                                                    |
| `ambito`        | `area_nombre` (traducir con un diccionario)                       |
| `direccion`     | unir `direccion_tipo_via`, `direccion_nombre_via`, `direccion_numero` |
| `contacto`      | `telefono_1`                                                      |
| `url`           | `pagina_web`                                                      |
| `localidad`     | `direccion_municipio_nombre`                                      |
| `provincia`     | `direccion_provincia_nombre`                                      |
| resto           | no hay → `""` / `None`                                            |

Cuidado: en esta fuente los valores vacíos aparecen como `"_U"`. Hay que convertirlos en `""`.

```python
AREA_A_AMBITO = {
    "Tercera Edad": "MAYORES",
    "Discapacidad": "DISCAPACIDAD",
    "Menores Y Juventud": "INFANCIA_Y_JUVENTUD",
    "Mujer": "MUJER",
    "Exclusión Social": "INCLUSION_SOCIAL",
    "Centros Ocupacionales": "EMPLEO_E_INSERCION_LABORAL",
    "Voluntariado": "VOLUNTARIADO_Y_PARTICIPACION_COMUNITARIA",
}
```
(Si `area_nombre` es `"Varios"`, se puede mirar `subarea_nombre`. Es opcional.)

### Catalunya (XML)

| Global          | Etiqueta del XML                                                  |
|-----------------|-------------------------------------------------------------------|
| `nombre`        | `nom_de_l_entitat`                                                |
| `direccion`     | `adre_a`                                                          |
| `codigo_postal` | `codi_postal`                                                     |
| `contacto`      | `tel_fon` y `correu_electr_nic`                                   |
| `url`           | `web`                                                             |
| `localidad`     | `municipi`                                                        |
| `provincia`     | **no hay**: se saca de los 2 primeros dígitos del código postal: `08` Barcelona, `17` Girona, `25` Lleida, `43` Tarragona |
| `ambito`        | **no hay**: todas son ONGD. Decidid en el equipo qué valor de `AMBITOS` usar |

---

## Orden recomendado

1. `leer_fuente()` de los tres extractores, comprobando cada `*_origen.json`.
2. `mapear()` del CSV, que es el más fácil, y comprobar `cv.json`.
3. `mapear()` del JSON.
4. `mapear()` del XML.

## Cargar en la BD (al final, sin tocar el código de la BD)

La BD ya tiene una función que recibe exactamente esta lista de registros:

```python
from ongfinder.db.repository import upsert_records
upsert_records(registros)   # registros = lo que hay en cv.json, canarias.json o cat.json
```

Hace falta tener la `DATABASE_URL` en `.env` y las dependencias instaladas
(`pip install -r requirements.txt`).
