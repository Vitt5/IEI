"""Bot general de enriquecimiento geográfico mediante Web Scraping (Selenium)."""
import re
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

driver = None
ESPERA = 15

# =====================================================================
# 1. GESTIÓN WEB DRIVER.
# =====================================================================

def get_driver():
    """Devuelve la instancia activa de Firefox o crea una nueva con la configuración adecuada."""
    global driver
    if driver is None:
        opts = webdriver.FirefoxOptions()
        # Rechaza permisos de geolocalización para que no salte ventana emergente
        opts.set_preference("permissions.default.geo", 2)
        driver = webdriver.Firefox(options=opts)
    return driver


def cerrar_cookies(d):
    """Cierra banners de cookies habituales si aparecen en pantalla."""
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


def cerrar_bot():
    """Cierra el navegador y libera la memoria RAM."""
    global driver
    if driver is not None:
        driver.quit()
        driver = None


# =====================================================================
# 2. MÉTODOS DE SCRAPING 
# =====================================================================

def coordenadas_desde_direccion(direccion: str, localidad: str = "", provincia: str = ""):
    """Scraping en coordenadas-gps.com para obtener (latitud, longitud)."""
    d = get_driver()
    texto = ", ".join(p for p in [direccion, localidad, provincia, "España"] if p) #quita si hay 2 ",", como que localidad, provincia o alguna de esta no esta, para hacer la búsqueda más limpia.

    try:
        d.get("https://www.coordenadas-gps.com/")
        cerrar_cookies(d)

        # Si WebGL falla en Selenium, mockeamos gl_map para que la web no se congele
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

        boton = WebDriverWait(d, ESPERA).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "button[onclick='codeAddress()']"))
        )
        d.execute_script("arguments[0].click();", boton)

        def coordenadas_listas(driver_):
            val = driver_.find_element(By.ID, "latitude").get_attribute("value")
            return val and val != "40.7127837" #ese número es el q esta predefinido para la caja. Comprobar q sea difere (de m ddddd d dd dddddfdfdfdfdfdfddfd)

        WebDriverWait(d, ESPERA).until(coordenadas_listas)
        time.sleep(3)

        lat = float(d.find_element(By.ID, "latitude").get_attribute("value").replace(",", "."))
        lon = float(d.find_element(By.ID, "longitude").get_attribute("value").replace(",", "."))
        return lat, lon

    except Exception as e:
        print(f"[!] No se pudo geolocalizar '{texto}': {type(e).__name__}: {e}")
        return None


def codigo_postal_desde_coordenadas(lat: float, lon: float) -> str | None:
    """Scraping en la interfaz web de OpenStreetMap para extraer el código postal."""
    d = get_driver()  # Reutilizamos el mismo navegador
    try:
        url = f"https://nominatim.openstreetmap.org/ui/reverse.html?lat={lat}&lon={lon}"
        d.get(url)
        time.sleep(2)

        cuerpo = d.find_element(By.TAG_NAME, "body").text
        match = re.search(r"\b\d{5}\b", cuerpo)
        if match:
            return match.group(0)

    except Exception as e:
        print(f"[!] No se pudo obtener CP para ({lat}, {lon}): {e}")

    return None


# =====================================================================
# 3. ORQUESTACIÓN Y ENRIQUECIMIENTO (Alto nivel: opera sobre el esquema global)
# =====================================================================

def enriquecer_registro(r: dict) -> dict:
    """Enriquece un registro del esquema global rellenando coordenadas y/o CP si faltan."""
    # 1. Si no tiene coordenadas pero tiene dirección -> geocodificación directa
    if (r.get("latitud") is None or r.get("longitud") is None) and r.get("direccion"):
        coords = coordenadas_desde_direccion(r["direccion"], r.get("localidad", ""), r.get("provincia", ""))
        if coords:
            r["latitud"], r["longitud"] = coords

    # 2. Si no tiene código postal pero ya tiene coordenadas -> geocodificación inversa
    if not r.get("codigo_postal") and r.get("latitud") is not None and r.get("longitud") is not None:
        cp = codigo_postal_desde_coordenadas(r["latitud"], r["longitud"])
        if cp:
            r["codigo_postal"] = cp

    return r


def enriquecer_registros(registros: list[dict], limite: int | None = None) -> list[dict]:
    """Enriquece una lista de registros asegurando que el navegador siempre se cierre al final."""
    total = len(registros) if limite is None else min(len(registros), limite)
    print(f"\n[+] Iniciando enriquecimiento con bot ({total} registros a procesar)...")

    try:
        a_procesar = registros[:limite] if limite is not None else registros
        for i, r in enumerate(a_procesar, start=1):
            print(f"[{i}/{total}] Enriqueciendo: {r.get('nombre', '')[:40]}...")
            enriquecer_registro(r)
            time.sleep(1)  # Pausa de cortesía para no saturar los servidores
    finally:
        cerrar_bot()  # Garantiza que Firefox no se quede abierto como proceso huérfano

    print("[+] Enriquecimiento completado con exito.\n")
    return registros