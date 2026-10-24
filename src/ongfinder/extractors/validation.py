"""Validación y reparación de los registros ya mapeados al esquema global (fase de limpieza del ETL).

Reglas:
- Se REPARAN (y se informa): espacios sobrantes, URL sin esquema o inválida, teléfono/email con
  formato inválido (se elimina el valor), coordenadas fuera de rango o con lat/lon intercambiadas,
  código postal sin cero inicial o incoherente con la provincia.
- Se RECHAZAN (y se informa): sin nombre, sin localidad o provincia, y duplicados
  (mismo nombre, localidad, provincia y ámbito).
"""
import re
import unicodedata

from ongfinder.extractors.common import Extraction

# Caja que contiene España (península, Baleares, Canarias, Ceuta y Melilla)
LAT_RANGO = (27.0, 44.5)
LON_RANGO = (-19.0, 5.0)

# Prefijo de código postal (código INE) por provincia; varios nombres por provincia (castellano/cooficial)
_PROVINCIAS = {
    "01": "alava/araba", "02": "albacete", "03": "alicante/alacant", "04": "almeria", "05": "avila",
    "06": "badajoz", "07": "illes balears/baleares", "08": "barcelona", "09": "burgos",
    "10": "caceres", "11": "cadiz", "12": "castellon/castello", "13": "ciudad real",
    "14": "cordoba", "15": "a coruna/la coruna", "16": "cuenca", "17": "girona/gerona",
    "18": "granada", "19": "guadalajara", "20": "gipuzkoa/guipuzcoa", "21": "huelva", "22": "huesca",
    "23": "jaen", "24": "leon", "25": "lleida/lerida", "26": "la rioja", "27": "lugo", "28": "madrid",
    "29": "malaga", "30": "murcia", "31": "navarra", "32": "ourense/orense", "33": "asturias",
    "34": "palencia", "35": "las palmas", "36": "pontevedra", "37": "salamanca",
    "38": "santa cruz de tenerife", "39": "cantabria", "40": "segovia", "41": "sevilla", "42": "soria",
    "43": "tarragona", "44": "teruel", "45": "toledo", "46": "valencia/valència", "47": "valladolid",
    "48": "bizkaia/vizcaya", "49": "zamora", "50": "zaragoza", "51": "ceuta", "52": "melilla",
}


def _sin_acentos(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", _sin_acentos(s).lower()).strip()


_PREFIJO_POR_NOMBRE = {n: cod for cod, nombres in _PROVINCIAS.items()
                       for n in map(_norm, nombres.split("/"))}


def prefijo_provincia(provincia: str) -> str | None:
    for parte in provincia.split("/"):
        if (cod := _PREFIJO_POR_NOMBRE.get(_norm(parte))):
            return cod
    return None


def _telefono_valido(tel: str) -> bool:
    digitos = re.sub(r"\D", "", tel)
    if len(digitos) > 9 and digitos.startswith("34"):
        digitos = digitos[2:]
    return bool(re.fullmatch(r"[6-9]\d{8}", digitos))


def _email_valido(email: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", email))


def _cambiar(out: Extraction, fila: int, rec: dict, campo: str, nuevo, motivo: str) -> None:
    if rec[campo] != nuevo:
        out.repair(fila, rec, campo, rec[campo], nuevo, motivo)
        rec[campo] = nuevo


def _reparar(out: Extraction, fila: int, rec: dict) -> None:
    for campo in ("nombre", "direccion", "localidad", "provincia"):
        _cambiar(out, fila, rec, campo, re.sub(r"\s+", " ", rec[campo]).strip(),
                 "espacios sobrantes normalizados")

    url = rec["url"]
    if url and not re.match(r"https?://", url):
        if re.fullmatch(r"[\w-]+(\.[\w-]+)+(/\S*)?", url):
            _cambiar(out, fila, rec, "url", "http://" + url, "URL sin esquema: se añade http://")
        else:
            _cambiar(out, fila, rec, "url", "", "URL inválida: se elimina")

    # contacto: "tel", o "tel//email" (CV)
    original = rec["contacto"]
    tel, _, email = original.partition("//")
    nuevo_tel = tel if not tel or _telefono_valido(tel) else ""
    nuevo_email = email if not email or _email_valido(email) else ""
    if nuevo_tel != tel:
        out.repair(fila, rec, "contacto.telefono", tel, "", "teléfono con formato inválido: se elimina")
    if nuevo_email != email:
        out.repair(fila, rec, "contacto.email", email, "", "email con formato inválido: se elimina")
    rec["contacto"] = (f"{nuevo_tel}//{nuevo_email}" if nuevo_tel or nuevo_email else "") \
        if "//" in original else nuevo_tel

    lat, lon = rec["latitud"], rec["longitud"]
    if lat is not None or lon is not None:
        en_rango = lambda la, lo: (la is not None and lo is not None
                                   and LAT_RANGO[0] <= la <= LAT_RANGO[1]
                                   and LON_RANGO[0] <= lo <= LON_RANGO[1])
        if en_rango(lat, lon):
            pass
        elif en_rango(lon, lat):
            out.repair(fila, rec, "latitud/longitud", f"{lat},{lon}", f"{lon},{lat}",
                       "latitud y longitud intercambiadas")
            rec["latitud"], rec["longitud"] = lon, lat
        else:
            out.repair(fila, rec, "latitud/longitud", f"{lat},{lon}", "",
                       "coordenadas fuera de rango o incompletas: se eliminan")
            rec["latitud"] = rec["longitud"] = None

    cp = rec["codigo_postal"]
    if cp:
        if re.fullmatch(r"\d{4}", cp):
            _cambiar(out, fila, rec, "codigo_postal", cp.zfill(5), "código postal sin cero inicial")
        cp = rec["codigo_postal"]
        prefijo = prefijo_provincia(rec["provincia"])
        if not re.fullmatch(r"\d{5}", cp):
            _cambiar(out, fila, rec, "codigo_postal", "", "código postal con formato inválido: se elimina")
        elif prefijo and cp[:2] != prefijo:
            _cambiar(out, fila, rec, "codigo_postal", "",
                     f"código postal incoherente con la provincia {rec['provincia']!r}: se elimina")


def depurar(out: Extraction) -> Extraction:
    """Valida los registros pendientes y rellena records/rejected/repaired."""
    vistos: dict[tuple, int] = {}
    for fila, rec in out.pendientes:
        _reparar(out, fila, rec)
        faltante = next((c for c in ("nombre", "localidad", "provincia") if not rec[c]), None)
        if faltante:
            out.reject(fila, f"valor faltante: {faltante}", rec)
            continue
        # Mismo nombre y localidad con distinto ámbito NO es duplicado: es un centro con varios servicios.
        clave = (_norm(rec["nombre"]), _norm(rec["localidad"]), _norm(rec["provincia"]), rec["ambito"])
        if clave in vistos:
            out.reject(fila, "duplicado", rec, f"igual que la fila {vistos[clave]}")
            continue
        vistos[clave] = fila
        out.records.append(rec)
    out.pendientes = []
    return out
