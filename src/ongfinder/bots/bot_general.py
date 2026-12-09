# MODIFICADO: se quitan el import de json y la URL de Nominatim (URL_CP).
# Por qué: antes el CP se sacaba con la API de Nominatim, metiendo lat/lon en la URL y leyendo
# el JSON. Ahora se hace con scraping completo de coordenadas-gps.com, igual que las coordenadas
# de Catalunya, así que ni el JSON ni esa URL hacen falta.
import re
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

driver = None
ESPERA = 15
URL_GPS = "https://www.coordenadas-gps.com/"
# NUEVO: valor que trae el campo #address al cargar la web.
# Por qué: el CP se lee de ese campo cuando la web lo rellena, así que hay que esperar a que deje
# de tener el valor inicial para saber que ya ha respondido.
DIRECCION_POR_DEFECTO = "New York, NY"


def get_driver():
    global driver
    if driver is None:
        opts = webdriver.FirefoxOptions()
        # Rechazar geolocalización automáticamente para evitar que el navegador se bloquee esperando permisos
        opts.set_preference("permissions.default.geo", 2)
        # MODIFICADO: se quita la preferencia "devtools.jsonview.enabled".
        # Por qué: solo servía para ver el JSON de Nominatim como texto plano, y ya no se abre ningún JSON.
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


# NUEVO: abre coordenadas-gps.com, cierra las cookies y simula el mapa si WebGL falla.
# Por qué: esto antes estaba solo dentro de coordenadas_desde_direccion. Ahora también lo usa
# codigo_postal_desde_coordenadas (que hace scraping en la misma web), así que se separa en una
# función para no repetir el código.
def abrir_coordenadas_gps(d):
    d.get(URL_GPS)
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


def coordenadas_desde_direccion(direccion: str, localidad: str = "", provincia: str = ""):
    # MODIFICADO: abrir la web, cerrar cookies y simular el mapa se hace ahora con abrir_coordenadas_gps().
    # Por qué: ese mismo código lo necesita también la búsqueda del CP. El scraping no cambia.
    d = get_driver()
    texto = ", ".join(p for p in [direccion, localidad, provincia, "España"] if p)

    try:
        abrir_coordenadas_gps(d)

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
       
        return None

# MODIFICADO (reescrita entera): obtiene el CP con scraping completo de coordenadas-gps.com.
# Escribe la latitud y la longitud en los campos de la web, pulsa "Obtener Dirección", espera a
# que la web escriba la dirección en el campo #address y saca de ahí el número de 5 cifras (el CP).
# Por qué: antes se usaba la API de Nominatim, metiendo lat/lon en la URL y leyendo el JSON, así que
# no era scraping de verdad. Ahora funciona igual que coordenadas_desde_direccion (la que usa
# Catalunya): se rellena el formulario, se pulsa el botón y se lee el resultado de la página.
# Esto se usa para la Comunitat Valenciana y para Canarias.
# Además ya no hace falta la pausa de 1,2 s, que era el límite de peticiones de Nominatim.
def codigo_postal_desde_coordenadas(lat: float, lon: float) -> str:
    """Obtiene el CP de la dirección que muestra coordenadas-gps.com para (lat, lon). "" si no hay."""
    d = get_driver()
    try:
        abrir_coordenadas_gps(d)

        # Escribir las coordenadas en los campos del formulario "GD (grados decimales)"
        for campo, valor in [("latitude", lat), ("longitude", lon)]:
            caja = WebDriverWait(d, ESPERA).until(EC.visibility_of_element_located((By.ID, campo)))
            caja.clear()
            caja.send_keys(str(valor))

        # Botón "Obtener Dirección" de la parte de grados decimales
        boton = WebDriverWait(d, ESPERA).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "button[onclick='codeLatLng(1)']"))
        )
        d.execute_script("arguments[0].click();", boton)

        # Esperar a que la web cambie la dirección por defecto por la de las coordenadas
        def direccion_lista(driver_):
            val = driver_.find_element(By.ID, "address").get_attribute("value")
            return val and val != DIRECCION_POR_DEFECTO

        WebDriverWait(d, ESPERA).until(direccion_lista)
        direccion = d.find_element(By.ID, "address").get_attribute("value")

    except Exception as e:   # la web no responde, no aparece el botón o no llega la dirección
        print(f"AVISO: No se pudo obtener CP para ({lat}, {lon}): {type(e).__name__}: {e}")
        return ""

    # Ej.: "Carrer de Benimodo, 46022 València, España" -> "46022"
    encontrado = re.search(r"\b\d{5}\b", direccion)
    if not encontrado:
        print(f"AVISO: La dirección de ({lat}, {lon}) no trae CP: '{direccion}'")
        return ""
    return encontrado.group()


def _direccion_para_buscar(direccion: str) -> str:
    """Se queda con "calle, número" y quita piso, puerta, local...: "Calle Juan Rejon, 141, 3º B"
    -> "Calle Juan Rejon, 141". Con esos datos de más el buscador a veces solo encuentra la ciudad."""
    m = re.match(r"^(.*?,\s*\d+[A-Za-z]?)(?=[\s,]|$)", direccion)
    return m.group(1) if m else direccion


def completar(registros: list[dict]) -> list[dict]:
    """Rellena a cada registro lo que le falte, sea de la fuente que sea.

    Primero las coordenadas (desde la dirección) y después el CP, porque el CP se saca de las coordenadas.
    Los dos datos se sacan con scraping completo de coordenadas-gps.com.
    No hay caché: en cada ejecución se hace el scraping de nuevo, para que se vea en el navegador.
    """
    for r in registros:
        if (r["latitud"] is None or r["longitud"] is None) and r["direccion"]:
            # Si ya se conoce el CP (Cataluña) se añade a la búsqueda: la dirección sale más precisa
            localidad = f'{r["codigo_postal"]} {r["localidad"]}'.strip()
            # "Barcelona, Barcelona" confunde al buscador: la provincia solo se añade si es otro nombre
            provincia = "" if r["provincia"].lower() == r["localidad"].lower() else r["provincia"]
            coords = coordenadas_desde_direccion(_direccion_para_buscar(r["direccion"]), localidad, provincia)
            if coords:
                r["latitud"], r["longitud"] = coords

        if not r["codigo_postal"] and r["latitud"] is not None and r["longitud"] is not None:
            r["codigo_postal"] = codigo_postal_desde_coordenadas(r["latitud"], r["longitud"]) or ""
            if r["codigo_postal"]:
                r["origen_cp"] = "las coordenadas"
                r["cp_por_scraping"] = True
            else:
                _cp_de_respaldo(r)
    return registros


def _cp_de_respaldo(r: dict) -> None:
    """Si las coordenadas caen en un punto sin CP (p. ej. una carretera fuera del casco urbano),
    se busca la dirección y, si tampoco, la localidad, y se toma el CP de ese punto.
    Las coordenadas del registro NO se cambian: solo se usa el punto para sacar el CP."""
    for direccion, motivo in ((r["direccion"], "la dirección"), ("", "la localidad")):
        if motivo == "la dirección" and not direccion:
            continue
        coords = coordenadas_desde_direccion(direccion, r["localidad"], r["provincia"])
        if coords:
            cp = codigo_postal_desde_coordenadas(*coords)
            if cp:
                r["codigo_postal"], r["origen_cp"], r["cp_por_scraping"] = cp, motivo, True
                return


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