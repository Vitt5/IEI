"""Ejecuta los tres extractores y carga el resultado en la BD: python3 main.py

Por cada fuente guarda en data/extraidos/:
  <fuente>_origen.json      -> resultado del PASO 1 (wrapper: el fichero tal cual, pasado a JSON)
  <fuente>.json             -> registros en el esquema global, ya completados por el bot
  <fuente>_descartados.json -> registros que no entran en la BD y el motivo

Por pantalla informa de los registros procesados en orden, indicando si han sido
añadidos con sus reparaciones o rechazados con su motivo.
"""
import re
import sys
from pathlib import Path

# Asegurar codificación UTF-8 en stdout para terminales Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from ongfinder.bots.bot_IA_ambitos import asignar_ambitos
from ongfinder.bots.bot_general import cerrar_bot, completar
from ongfinder.db.connection import init_db
from ongfinder.db.repository import upsert_records
from ongfinder.extractors import extractor_canarias, extractor_cat, extractor_cv
from ongfinder.extractors.comun import guardar_json

EXTRACTORES = {"cv": extractor_cv, "canarias": extractor_canarias, "cat": extractor_cat}

# Nº de registros por fuente que se procesan (bot + BD). Sirve para probar con los datasets
# grandes de ahora sin esperar horas al bot. Poner None para procesarlos todos.
LIMITE_PRUEBAS = None


def motivo_descarte(registro: dict, prefijos_cp: tuple) -> str | None:
    """Devuelve por qué el registro no puede entrar en la BD, o None si es válido."""
    if registro["ambito"] is None:
        return "sin ámbito"
    cp = registro["codigo_postal"]
    if not cp:
        return "sin código postal"
    if not re.fullmatch(r"\d{5}", cp):
        return f"código postal mal formado ({cp})"
    if not cp.startswith(prefijos_cp):
        return f"código postal de otra comunidad ({cp})"
    return None


def separar_validos(registros: list[dict], prefijos_cp: tuple) -> tuple[list[dict], list[dict]]:
    """Separa los registros que entran en la BD de los descartados (con su motivo, para informar)."""
    validos, descartados = [], []
    for r in registros:
        motivo = motivo_descarte(r, prefijos_cp)
        if motivo:
            descartados.append({**r, "motivo": motivo})
        else:
            validos.append(r)
    return validos, descartados


def completar_e_informar(registros: list[dict]) -> list[dict]:
    """Llama al bot y anota en "reparaciones" los valores que faltaban y ha conseguido rellenar."""
    faltaba = [(r["latitud"] is None, not r["codigo_postal"]) for r in registros]
    registros = completar(registros)
    for r, (sin_coords, sin_cp) in zip(registros, faltaba):
        if sin_coords and r["latitud"] is not None:
            r["reparaciones"].append(f"coordenadas obtenidas por scraping a partir de la dirección "
                                     f"(lat {r['latitud']:.6f}, lon {r['longitud']:.6f})")
        if sin_cp and r["codigo_postal"]:
            r["reparaciones"].append(f"código postal {r['codigo_postal']} obtenido por scraping "
                                     f"a partir de las coordenadas")
    return registros


try:
    init_db()   # crea las tablas si no existen (es idempotente)
    for nombre, extractor in EXTRACTORES.items():
        origen = extractor.leer_fuente()
        guardar_json(origen, f"{nombre}_origen.json")

        # Diccionario para rastrear el resultado de cada registro por su índice original
        seguimiento: dict[int, dict] = {}
        globales = []
        descartados_mapeo = []

        for idx, r_orig in enumerate(origen):
            r_map = extractor.mapear(r_orig)
            if r_map is not None:
                r_map["orig_idx"] = idx
                globales.append(r_map)
            else:
                motivo = getattr(extractor, "motivo_descarte_mapeo", lambda r: "descartado en mapeo")(r_orig)
                nom = (r_orig.get("denominacion") or r_orig.get("nombre") or r_orig.get("nom_de_l_entitat") or "").strip()
                if not nom:
                    nif = r_orig.get("nif") or r_orig.get("cif_entitat") or ""
                    nom = f"Entidad sin denominación (NIF: {nif})" if nif else "Entidad sin nombre"
                descarte = {"nombre": nom, "motivo": motivo, "orig_idx": idx}
                descartados_mapeo.append(descarte)
                seguimiento[idx] = {"estado": "rechazado", "nombre": nom, "motivo": motivo}

        mapeados = len(globales)
        if LIMITE_PRUEBAS is not None:
            globales = globales[:LIMITE_PRUEBAS]

        # La IA pone el ámbito a los registros que no lo traen (hoy, los de Cataluña)
        globales = asignar_ambitos(globales)

        # Sin ámbito no se puede cargar (columna NOT NULL), así que se descarta antes de gastar
        # tiempo en el bot de coordenadas
        con_ambito = []
        sin_ambito = []
        for r in globales:
            idx = r.get("orig_idx")
            if r["ambito"] is not None:
                con_ambito.append(r)
            else:
                d = {**r, "motivo": "sin ámbito"}
                sin_ambito.append(d)
                if idx is not None:
                    seguimiento[idx] = {"estado": "rechazado", "nombre": r["nombre"], "motivo": "sin ámbito"}

        # Coordenadas y CP que le falten a cada registro, sea de la fuente que sea
        con_ambito = completar_e_informar(con_ambito)
        guardar_json(con_ambito, f"{nombre}.json")

        validos, descartados_cp = separar_validos(con_ambito, extractor.PREFIJOS_CP)
        for d in descartados_cp:
            idx = d.get("orig_idx")
            if idx is not None:
                seguimiento[idx] = {"estado": "rechazado", "nombre": d["nombre"], "motivo": d["motivo"]}

        for v in validos:
            idx = v.get("orig_idx")
            if idx is not None:
                seguimiento[idx] = {
                    "estado": "anadido",
                    "nombre": v["nombre"],
                    "reparaciones": v.get("reparaciones", []),
                }

        descartados = descartados_mapeo + sin_ambito + descartados_cp
        guardar_json(descartados, f"{nombre}_descartados.json")

        cargados = upsert_records(validos)

        nombre_comunidad = {
            "cv": "Comunitat Valenciana",
            "canarias": "Canarias",
            "cat": "Catalunya",
        }.get(nombre, nombre.upper())

        print(f"\n{'='*75}")
        print(f"Comunidad Autónoma: {nombre_comunidad}")
        print(f"  Datos leídos: {len(origen)} | Mapeados: {mapeados} | Procesados: {len(globales)} | "
              f"Cargados en la BD: {cargados} | Descartados: {len(descartados)}")
        print(f"{'-'*75}")

        # Listar los datos en el orden en que salieron del origen
        for idx in range(len(origen)):
            if idx not in seguimiento:
                continue
            item = seguimiento[idx]
            if item["estado"] == "anadido":
                print(f" [✓] Añadido: {item['nombre']}")
                for rep in item.get("reparaciones", []):
                    print(f"       - {rep}")
            else:
                print(f" [✗] Rechazado: {item['nombre']} -> {item['motivo']}")
        print(f"{'='*75}")
finally:
    cerrar_bot()   # cierra Firefox aunque algo falle a mitad
