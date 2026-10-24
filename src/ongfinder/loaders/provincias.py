"""Códigos INE de provincia. Coinciden con los dos primeros dígitos del código postal."""
import unicodedata

PROVINCIAS = {
    "01": "Araba/Álava", "02": "Albacete", "03": "Alicante/Alacant", "04": "Almería", "05": "Ávila",
    "06": "Badajoz", "07": "Illes Balears", "08": "Barcelona", "09": "Burgos", "10": "Cáceres",
    "11": "Cádiz", "12": "Castellón/Castelló", "13": "Ciudad Real", "14": "Córdoba", "15": "A Coruña",
    "16": "Cuenca", "17": "Girona", "18": "Granada", "19": "Guadalajara", "20": "Gipuzkoa",
    "21": "Huelva", "22": "Huesca", "23": "Jaén", "24": "León", "25": "Lleida", "26": "La Rioja",
    "27": "Lugo", "28": "Madrid", "29": "Málaga", "30": "Murcia", "31": "Navarra", "32": "Ourense",
    "33": "Asturias", "34": "Palencia", "35": "Las Palmas", "36": "Pontevedra", "37": "Salamanca",
    "38": "Santa Cruz de Tenerife", "39": "Cantabria", "40": "Segovia", "41": "Sevilla", "42": "Soria",
    "43": "Tarragona", "44": "Teruel", "45": "Toledo", "46": "Valencia/València", "47": "Valladolid",
    "48": "Bizkaia", "49": "Zamora", "50": "Zaragoza", "51": "Ceuta", "52": "Melilla",
}

# Otras formas de escribir el nombre que aparecen en las fuentes
_ALIAS = {
    "alava": "01", "araba": "01", "alicante": "03", "alacant": "03", "baleares": "07",
    "islas baleares": "07", "illes balears": "07", "castellon": "12", "castello": "12",
    "la coruna": "15", "coruna": "15", "gerona": "17", "guipuzcoa": "20", "lerida": "25",
    "rioja": "26", "orense": "32", "nafarroa": "31", "tenerife": "38", "valencia": "46",
    "vizcaya": "48",
}


def sin_acentos(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _clave(nombre: str) -> str:
    return " ".join(sin_acentos(nombre).lower().replace("provincia de ", "").split())


_POR_NOMBRE = {_clave(parte): cod for cod, n in PROVINCIAS.items() for parte in n.split("/")} | _ALIAS


def codigo_provincia(nombre: str = "", codigo_postal: str = "") -> str | None:
    """Código INE de la provincia, a partir del código postal o, si no hay, del nombre."""
    if len(codigo_postal) == 5 and codigo_postal[:2] in PROVINCIAS:
        return codigo_postal[:2]
    return _POR_NOMBRE.get(_clave(nombre))
