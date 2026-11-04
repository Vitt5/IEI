import json
import re
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

from ongfinder.extractors.comun import SALIDA

driver = None
ESPERA = 15
URL_CP = "https://nominatim.openstreetmap.org/reverse?format=json&lat={lat}&lon={lon}&zoom=18&addressdetails=1"
# Resultados ya obtenidos, para no repetir búsquedas cada vez que se ejecuta main.py
CACHE = SALIDA / "cache_bot.json"


def get_driver():
    global driver
    if driver is None:
        opts = webdriver.FirefoxOptions()
        # Rechazar geolocalización automáticamente para evitar que el navegador se bloquee esperando permisos
        opts.set_preference("permissions.default.geo", 2)
        # Muestra el JSON de Nominatim como texto plano (si no, Firefox lo pinta con su visor)
        opts.set_preference("devtools.jsonview.enabled", False)
        driver = webdriver.Firefox(options=opts)
    return driver


def cerrar_cookies(d):
    """Cierra banners de cookies comunes. Si no hay banner, no hace nada."""
    selectores = [
        (By.CSS_SELECTOR, "button.fc-cta-consent, .fc-primary-button"),
        (By.ID, "onetrust-accept-btn-handler"),
        (By.XPATH, "//button[contains(., 'Aceptar') or contains(., 'Accept') or contains(., 'Consent')]"),
    ]
    for by, sel in selectores:
        try:
            WebDriverWait(d, 3).until(EC.element_to_be_clickable((by, sel))).click()
            return
        except TimeoutException:
            continue


def coordenadas_desde_direccion(direccion: str, localidad: str = "", provincia: str = ""):
    d = get_driver()
    texto = ", ".join(p for p in [direccion, localidad, provincia, "España"] if p)

    try:
        d.get("https://www.coordenadas-gps.com/")
        cerrar_cookies(d)

        # Si WebGL falla en Selenium, mockeamos gl_map para que la web pueda rellenar los inputs
        d.execute_script("""
            if (typeof window.gl_map === 'undefined' || window.gl_map === null) {
                window.gl_map = { setCenter: function() {}, addControl: function() {}, scrollZoom: { disable: function() {} }, on: function() {} };
                window.gl_popup = { setHTML: function() { return this; }, addTo: function() { return this; } };
                window.gl_marker = { setLngLat: function() { return this; }, setPopup: function() { return this; }, addTo: function() { return this; }, getLngLat: function() { return { lat: 0, lng: 0 }; } };
                window.mapLoaded = 1;
            }
        """)

        caja = WebDriverWait(d, ESPERA).until(EC.visibility_of_element_located((By.ID, "address")))
        caja.clear()
        caja.send_keys(texto)

        # Botón específico de búsqueda por dirección
        boton = WebDriverWait(d, ESPERA).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "button[onclick='codeAddress()']"))
        )
        d.execute_script("arguments[0].click();", boton)

        # Esperar a que el valor de latitud no esté vacío ni sea el valor por defecto (NYC: 40.7127837)
        def coordenadas_listas(driver_):
            val = driver_.find_element(By.ID, "latitude").get_attribute("value")
            return val and val != "40.7127837"

        WebDriverWait(d, ESPERA).until(coordenadas_listas)
        time.sleep(4)

        lat = float(d.find_element(By.ID, "latitude").get_attribute("value").replace(",", "."))
        lon = float(d.find_element(By.ID, "longitude").get_attribute("value").replace(",", "."))
        return lat, lon

    except Exception as e:
        print(f"AVISO: No se pudo geolocalizar '{texto}': {type(e).__name__}: {e}")
        d.save_screenshot("error_coordenadas.png")
        return None

def codigo_postal_desde_coordenadas(lat: float, lon: float) -> str:
    """Obtiene el código postal leyendo el campo postcode del JSON que muestra Nominatim. "" si no hay."""
    d = get_driver()
    try:
        d.get(URL_CP.format(lat=lat, lon=lon))
        texto = d.find_element(By.TAG_NAME, "body").text   # el navegador muestra el JSON como texto
        cp = json.loads(texto)["address"]["postcode"]
    except Exception as e:                                # JSON roto, sin postcode o fallo de red
        print(f"AVISO: No se pudo obtener CP para ({lat}, {lon}): {type(e).__name__}: {e}")
        return ""
    finally:
        time.sleep(1.2)   # Nominatim permite como máximo 1 petición por segundo
    return cp if re.fullmatch(r"\d{5}", cp) else ""


def cargar_cache() -> dict:
    if CACHE.exists():
        with open(CACHE, encoding="utf-8") as f:
            return json.load(f)
    return {}


def guardar_cache(cache: dict) -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    with open(CACHE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def buscar_con_cache(cache: dict, clave: str, buscar):
    """Devuelve el valor guardado en la caché o lo busca. Los fallos no se guardan, así se reintentan."""
    if clave not in cache:
        valor = buscar()
        if valor:
            cache[clave] = valor
    return cache.get(clave)


def completar(registros: list[dict]) -> list[dict]:
    """Rellena a cada registro lo que le falte, sea de la fuente que sea.

    Primero las coordenadas (desde la dirección) y después el CP, porque el CP se saca de las coordenadas.
    """
    cache = cargar_cache()
    try:
        for r in registros:
            if (r["latitud"] is None or r["longitud"] is None) and r["direccion"]:
                clave = f"coord|{r['direccion']}|{r['localidad']}|{r['provincia']}"
                coords = buscar_con_cache(cache, clave, lambda: coordenadas_desde_direccion(
                    r["direccion"], r["localidad"], r["provincia"]))
                if coords:
                    r["latitud"], r["longitud"] = coords

            if not r["codigo_postal"] and r["latitud"] is not None and r["longitud"] is not None:
                clave = f"cp|{r['latitud']:.6f}|{r['longitud']:.6f}"
                r["codigo_postal"] = buscar_con_cache(cache, clave, lambda: codigo_postal_desde_coordenadas(
                    r["latitud"], r["longitud"])) or ""
    finally:
        guardar_cache(cache)   # también si se corta a mitad (Ctrl+C o error), para no perder lo buscado
    return registros


def cerrar_bot():
    """Cierra el navegador al terminar."""
    global driver
    if driver is not None:
        driver.quit()
        driver = None


if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("🚀 INICIANDO PRUEBA AISLADA DEL BOT")
    print("=" * 50)

    # 1. Probar coordenadas -> Código Postal (lo que necesita la Comunitat Valenciana)
    lat_valencia, lon_valencia = 39.4532543, -0.3910983
    print(f"\n1. Probando Código Postal para ({lat_valencia}, {lon_valencia})...")
    cp = codigo_postal_desde_coordenadas(lat_valencia, lon_valencia)
    print(f"   👉 Código Postal devuelto: {cp}")
    

    # 2. Probar Dirección -> Coordenadas (lo que necesita Canarias/Catalunya)
    calle = "Calle de Benimodo,"
    ciudad = "Valencia"
    print(f"\n2. Probando Coordenadas para '{calle}, {ciudad}'...")
    coords = coordenadas_desde_direccion(calle, "Valencia")
    print(f"   👉 Coordenadas devueltas: {coords}")

    # 3. Cerrar el navegador
    cerrar_bot()
    print("\n" + "=" * 50)
    print("✅ PRUEBA COMPLETADA")
    print("=" * 50 + "\n")