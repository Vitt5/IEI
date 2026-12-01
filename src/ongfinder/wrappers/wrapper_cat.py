"""Wrapper Catalunya (fuente XML).

API REST que lee el XML original y lo devuelve en JSON, entidad a entidad y SIN transformar:
no conoce el esquema global ni corrige nada (eso es trabajo del extractor CAT).

Arrancar (desde la raíz del proyecto):
    uvicorn ongfinder.wrappers.wrapper_cat:app --port 8002 --app-dir src
Documentación: http://localhost:8002/docs
"""
import xml.etree.ElementTree as ET

from fastapi import FastAPI, HTTPException

from ongfinder.extractors.comun import DATA

app = FastAPI(
    title="Wrapper Catalunya",
    description="Devuelve el XML de entidades de Catalunya en formato JSON, "
                "sin transformar: una etiqueta <entitat> del XML = un objeto JSON con las mismas "
                "etiquetas y los valores como texto, tal cual vienen en el fichero.",
    version="1.0.0",
)

# Ruta del dataset original (XML) que sirve este wrapper
ORIGEN = DATA / "Entitats_ONGD_pretty.xml"

# Ejemplo que aparece en Swagger (/docs): una entidad real del XML
EJEMPLO = [{
    "n_mero_registre": "266",
    "nom_de_l_entitat": "FundacióServeiGironídePedagogiaSocial",
    "naturalesa": "Fundació",
    "cif_entitat": "G17148693",
    "adre_a": "PlaçaLluísCompanys,12",
    "codi_postal": "17003",
    "municipi": "Girona",
    "tel_fon": "972213050",
    "tel_fon_m_bil": "",
    "correu_electr_nic": "info@fundaciosergiorg",
    "web": "http://wwwfundaciosergiorg",
}]


@app.get(
    "/entidades",
    summary="Todas las entidades de la fuente CAT",
    response_description="Lista con una entrada por <entitat> del XML (etiquetas y valores tal cual).",
    responses={
        200: {"content": {"application/json": {"example": EJEMPLO}}},
        503: {"description": "No se puede leer el fichero XML de origen",
              "content": {"application/json": {"example": {
                  "detail": "No se encuentra el fichero de origen Entitats_ONGD_pretty.xml"}}}},
    },
)
def entidades() -> list[dict[str, str]]:
    """Lee `Entitats_ONGD_pretty.xml` y devuelve todas sus entidades en JSON.

    - Las claves son los nombres de las etiquetas hijas de cada `<entitat>`.
    - Los valores se devuelven como texto, sin limpiar ni separar palabras
      (p. ej. `"municipi": "SantaColomadeGramenet"` sale tal cual).
    """
    try:
        raiz = ET.parse(ORIGEN).getroot()
        registros = []
        for entitat in raiz:
            registro = {}
            for hijo in entitat:
                registro[hijo.tag] = hijo.text or ""
            registros.append(registro)
        return registros
    except FileNotFoundError:
        raise HTTPException(status_code=503,
                            detail=f"No se encuentra el fichero de origen {ORIGEN.name}")
    except (OSError, ET.ParseError) as e:
        raise HTTPException(status_code=503,
                            detail=f"No se puede leer el fichero de origen {ORIGEN.name}: {e}")
