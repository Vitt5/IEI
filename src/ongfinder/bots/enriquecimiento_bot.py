
"""Bot (Selenium + Nominatim) que completa los datos que faltan en las fuentes.

- Coordenadas (lat, lon) a partir de dirección, localidad y provincia.
- Código postal a partir de geocodificación inversa o directa.
"""
import logging
import re
from typing import Optional, Tuple, Dict, List
import requests
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import (
    UnexpectedAlertPresentException, NoAlertPresentException, TimeoutException
)

logger = logging.getLogger("ongfinder.bot")


class BotGeolocalizador:
    """Gestiona el navegador Selenium y el fallback con Nominatim para geolocalizar."""

    def __init__(self, headless: bool = True):
        self.headless = headless
        self.driver: Optional[webdriver.Firefox] = None
        self._cache_coords: Dict[str, Optional[Tuple[float, float]]] = {}
        self._cache_cp: Dict[Tuple[float, float], Optional[str]] = {}

    def _iniciar_driver(self):
        """Inicialización perezosa (lazy) del navegador: solo se abre si se necesita."""
        if self.driver is None:
            opciones = webdriver.FirefoxOptions()
            if self.headless:
                opciones.add_argument("-headless")
            opciones.set_capability("unhandledPromptBehavior", "ignore")
            self.driver = webdriver.Firefox(options=opciones)

    def cerrar(self):
        """Cierra el navegador al finalizar todo el lote de extracción."""
        if self.driver:
            self.driver.quit()
            self.driver = None

    @staticmethod
    def _variantes_direccion(direccion: str, localidad: str, provincia: str) -> List[str]:
        base = re.sub(r"^\s*C/\s*", "Calle ", direccion.strip(), flags=re.I)
        variantes = [
            f"{base}, {localidad}, {provincia}, España",
            f"{base}, {localidad}, España",
            f"{base}, {provincia}, España",
            f"{base}, España",
        ]
        return list(dict.fromkeys(variantes))

    def _cerrar_alert(self):
        try:
            alerta = self.driver.switch_to.alert
            texto = alerta.text
            alerta.accept()
            return texto
        except (NoAlertPresentException, Exception):
            return None

    def _scraping_web(self, direccion_completa: str) -> Optional[Tuple[float, float]]:
        """Intento mediante Selenium en coordenadas-gps.com."""
        self._iniciar_driver()
        try:
            self.driver.get("https://www.coordenadas-gps.com/")
            caja = self.driver.find_element(By.ID, "address")
            caja.clear()
            caja.send_keys(direccion_completa)

            boton = self.driver.find_element(By.CSS_SELECTOR, "button[onclick='codeAddress()']")
            self.driver.execute_script("arguments[0].click();", boton)

            def listo(d):
                if self._cerrar_alert():
                    return False
                val = d.find_element(By.ID, "latitude").get_attribute("value")
                return val != "" and val is not None

            WebDriverWait(self.driver, 5).until(listo)
            lat = float(self.driver.find_element(By.ID, "latitude").get_attribute("value"))
            lon = float(self.driver.find_element(By.ID, "longitude").get_attribute("value"))
            return lat, lon
        except Exception:
            return None

    @staticmethod
    def _consulta_nominatim(direccion_completa: str) -> Optional[Tuple[float, float]]:
        """Fallback rápido vía API REST de OpenStreetMap."""
        try:
            r = requests.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": direccion_completa, "format": "json", "limit": 1, "countrycodes": "es"},
                headers={"User-Agent": "IEI-ONG-Finder-Academic/1.0"},
                timeout=5,
            )
            r.raise_for_status()
            data = r.json()
            if data:
                return float(data[0]["lat"]), float(data[0]["lon"])
        except Exception:
            pass
        return None

    def obtener_coordenadas(self, direccion: str, localidad: str, provincia: str) -> Optional[Tuple[float, float]]:
        if not direccion and not localidad:
            return None

        clave = f"{direccion.lower()}|{localidad.lower()}|{provincia.lower()}"
        if clave in self._cache_coords:
            return self._cache_coords[clave]

        for var in self._variantes_direccion(direccion, localidad, provincia):
            # 1. Intento con Selenium
            coords = self._scraping_web(var)
            if coords:
                self._cache_coords[clave] = coords
                return coords

            # 2. Respaldo con Nominatim
            coords = self._consulta_nominatim(var)
            if coords:
                self._cache_coords[clave] = coords
                return coords

        self._cache_coords[clave] = None
        return None

    def obtener_cp_desde_coordenadas(self, lat: float, lon: float) -> Optional[str]:
        """Geocodificación inversa para obtener el código postal."""
        if (lat, lon) in self._cache_cp:
            return self._cache_cp[(lat, lon)]
        try:
            r = requests.get(
                "https://nominatim.openstreetmap.org/reverse",
                params={"lat": lat, "lon": lon, "format": "jsonv2"},
                headers={"User-Agent": "IEI-ONG-Finder-Academic/1.0"},
                timeout=5,
            )
            r.raise_for_status()
            cp = r.json().get("address", {}).get("postcode")
            if cp:
                cp = re.sub(r"\D", "", cp).zfill(5)
                self._cache_cp[(lat, lon)] = cp
                return cp
        except Exception:
            pass
        self._cache_cp[(lat, lon)] = None
        return None


# ==============================================================================
# Funciones públicas de interfaz para los extractores del proyecto
# ==============================================================================
_BOT_GLOBAL = BotGeolocalizador(headless=True)


def coordenadas_desde_direccion(direccion: str, localidad: str, provincia: str) -> Optional[Tuple[float, float]]:
    return _BOT_GLOBAL.obtener_coordenadas(direccion, localidad, provincia)


def codigo_postal_desde_coordenadas(lat: float, lon: float) -> Optional[str]:
    return _BOT_GLOBAL.obtener_cp_desde_coordenadas(lat, lon)


def cerrar_bot():
    """Libera el WebDriver de Selenium."""
    _BOT_GLOBAL.cerrar()


def enriquecer_pendientes(out) -> None:
    """Recorre out.pendientes, rellena las coordenadas o CP vacíos y deja listo para depurar()."""
    for fila, rec in out.pendientes:
        # 1. Si no tiene coordenadas pero tiene dirección
        if rec.get("latitud") is None or rec.get("longitud") is None:
            if rec.get("direccion") or rec.get("localidad"):
                coords = coordenadas_desde_direccion(
                    rec.get("direccion", ""),
                    rec.get("localidad", ""),
                    rec.get("provincia", "")
                )
                if coords:
                    rec["latitud"], rec["longitud"] = coords

        # 2. Si no tiene código postal pero ya tiene coordenadas
        if not rec.get("codigo_postal") and rec.get("latitud") and rec.get("longitud"):
            cp = codigo_postal_desde_coordenadas(rec["latitud"], rec["longitud"])
            if cp:
                rec["codigo_postal"] = cp


