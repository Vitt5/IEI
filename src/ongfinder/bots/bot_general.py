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

from ongfinder.config import DATA_DIR

driver = None
cookies_cerradas = False   # el banner de cookies solo sale la primera vez: luego no se espera por él
ESPERA = 15
URL_GPS = "https://www.coordenadas-gps.com/"
# La web abre centrada en Nueva York: el campo #address trae "New York, NY, USA" y la latitud
# 40.7127837 hasta que responde a nuestra búsqueda. Mientras se vean, la respuesta aún no ha llegado.
DIRECCION_POR_DEFECTO = "New York"
LATITUD_POR_DEFECTO = "40.7127837"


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


ESPERA_CONSENTIMIENTO = 10   # s que se espera, solo en la primera página, a que salga el aviso

# Botón de "aceptar" de las plataformas de consentimiento más habituales. coordenadas-gps.com usa
# la de Google ("coordenadas-gps.com solicita tu consentimiento para usar tus datos personales",
# botón "Consentir"), pero según la red o el país puede salir otra o ninguna.
SELECTORES_CONSENTIMIENTO = [
    "button.fc-cta-consent",                                    # Google (Funding Choices)
    "#onetrust-accept-btn-handler",                             # OneTrust
    "#didomi-notice-agree-button",                              # Didomi
    ".qc-cmp2-summary-buttons button[mode='primary']",          # Quantcast
    "#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll",   # Cookiebot
    "#CybotCookiebotDialogBodyButtonAccept",
    ".cky-btn-accept",                                          # CookieYes
    ".cmplz-accept",                                            # Complianz
]
# Si no encaja ningún selector: botón cuyo texto contenga una de estas palabras
_MINUSCULAS = "translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁÉÍÓÚ', 'abcdefghijklmnopqrstuvwxyzáéíóú')"
_PALABRAS = ("consentir", "aceptar", "acepto", "accept", "agree", "de acuerdo", "permitir todo", "allow all")
XPATH_CONSENTIMIENTO = ("//button[" + " or ".join(f"contains({_MINUSCULAS}, '{p}')" for p in _PALABRAS) + "]"
                        " | //*[@role='button'][" + " or ".join(f"contains({_MINUSCULAS}, '{p}')" for p in _PALABRAS) + "]")


# NUEVO: pistas para distinguir el iframe de un aviso de consentimiento del de un anuncio
_MARCOS_CONSENTIMIENTO = ("consent", "cmp", "cookie", "privacy", "fundingchoices", "fc-", "didomi",
                          "onetrust", "quantcast", "cookiebot")
_MARCOS_ANUNCIO = ("googlesyndication", "doubleclick", "google_ads", "aswift", "adservice", "safeframe")

# NUEVO: JavaScript que quita de la página los anuncios y las capas que tapan el formulario:
# iframes y bloques de anuncios de Google, el anuncio a pantalla completa ("vignette", que añade
# #google_vignette a la URL) y cualquier capa fija con z-index alto que no sea el aviso de
# consentimiento ni contenga el formulario. Devuelve cuántos elementos ha quitado.
JS_QUITAR_ANUNCIOS = """
    let quitados = 0;
    const quitar = el => { if (el && el.parentNode) { el.parentNode.removeChild(el); quitados++; } };
    const formulario = ['address', 'latitude', 'longitude'].map(id => document.getElementById(id));
    const tieneFormulario = el => formulario.some(f => f && el.contains(f));
    const esConsentimiento = el => !!el.closest('.fc-consent-root, .fc-dialog-container, #onetrust-banner-sdk, #didomi-host, #CybotCookiebotDialog, .qc-cmp2-container');
    document.querySelectorAll(
        'iframe[src*="googlesyndication"], iframe[src*="doubleclick"], iframe[id^="aswift"], iframe[id^="google_ads"], ' +
        'ins.adsbygoogle, [id^="google_vignette"], [id*="google_vignette"], div[id^="aswift"], .google-auto-placed, ' +
        '[data-vignette-loaded], [data-anchor-status]'
    ).forEach(el => { if (!tieneFormulario(el)) quitar(el); });
    document.querySelectorAll('body *').forEach(el => {
        const st = getComputedStyle(el);
        if ((st.position === 'fixed' || st.position === 'sticky') && parseInt(st.zIndex || '0', 10) >= 1000
                && !esConsentimiento(el) && !tieneFormulario(el)) quitar(el);
    });
    if (location.hash.indexOf('google_vignette') !== -1) history.replaceState(null, '', location.pathname + location.search);
    document.body.style.overflow = 'auto';
    document.documentElement.style.overflow = 'auto';
    return quitados;
"""


def quitar_anuncios(d) -> None:
    """NUEVO: quita anuncios y capas que tapan la web antes de escribir y de pulsar.
    Por qué: en las cargas del 21/12 la captura de fallo mostraba la web llena de anuncios y
    muchos registros se quedaban sin coordenadas o sin CP."""
    try:
        n = d.execute_script(JS_QUITAR_ANUNCIOS)
        if n:
            print(f"[bot] Quitados {n} anuncios o capas de la web")
    except Exception:
        pass


def _pulsar_consentimiento(d) -> bool:
    """Busca un botón de aceptar visible (en la página y en sus iframes) y lo pulsa. True si lo pulsa."""
    def en_documento_actual() -> bool:
        candidatos = [e for sel in SELECTORES_CONSENTIMIENTO for e in d.find_elements(By.CSS_SELECTOR, sel)]
        candidatos += d.find_elements(By.XPATH, XPATH_CONSENTIMIENTO)
        for boton in candidatos:
            try:
                if boton.is_displayed():
                    d.execute_script("arguments[0].click();", boton)   # por JS: no le afecta el overlay
                    return True
            except Exception:
                continue
        return False

    if en_documento_actual():
        return True
    # Algunas plataformas meten el aviso en un iframe.
    # MODIFICADO: solo se entra en iframes que parecen de consentimiento (antes se entraba en todos
    # menos los de Twitter). Por qué: los anuncios también van en iframes y traen botones como
    # "Accept" o "De acuerdo"; el clic genérico podía pulsar un anuncio y sacar al bot de la web.
    for marco in d.find_elements(By.TAG_NAME, "iframe"):
        datos = " ".join((marco.get_attribute(a) or "") for a in ("src", "id", "name", "title")).lower()
        if not any(p in datos for p in _MARCOS_CONSENTIMIENTO) or any(p in datos for p in _MARCOS_ANUNCIO):
            continue
        if not marco.is_displayed():
            continue
        try:
            d.switch_to.frame(marco)
            if en_documento_actual():
                return True
        except Exception:
            pass
        finally:
            d.switch_to.default_content()
    return False


def cerrar_cookies(d):
    """Acepta el aviso de consentimiento/cookies si aparece. Si no hay aviso, no hace nada.

    En la primera página se espera hasta ESPERA_CONSENTIMIENTO s a que salga, porque en equipos
    lentos (la VM) aparece unos segundos después de cargar. En las siguientes páginas solo se mira
    una vez, sin esperar: normalmente ya no sale porque el navegador recuerda la cookie, pero si
    vuelve a salir se acepta igual. (Antes solo se miraba en la primera página, con 3 s por
    selector: si el aviso tardaba más, se quedaba tapando la web el resto de la carga.)"""
    global cookies_cerradas
    limite = time.monotonic() + (0 if cookies_cerradas else ESPERA_CONSENTIMIENTO)
    cookies_cerradas = True
    while True:
        if _pulsar_consentimiento(d):
            print("[bot] Aviso de consentimiento de la web aceptado")
            time.sleep(1)   # a que se cierre el aviso
            return
        if time.monotonic() >= limite:
            return
        time.sleep(0.5)


def _captura_fallo(d, que: str) -> None:
    """Guarda una captura de la web cuando el scraping falla, para ver qué había en pantalla
    (p. ej. un aviso que no se ha podido cerrar). Se sobrescribe en cada fallo."""
    try:
        ruta = DATA_DIR / "extraidos" / "bot_fallo.png"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        d.save_screenshot(str(ruta))
        print(f"       (captura de la web al fallar {que}: {ruta})")
    except Exception:
        pass


# NUEVO: abre coordenadas-gps.com, cierra las cookies y simula el mapa si WebGL falla.
# Por qué: esto antes estaba solo dentro de coordenadas_desde_direccion. Ahora también lo usa
# codigo_postal_desde_coordenadas (que hace scraping en la misma web), así que se separa en una
# función para no repetir el código.
def abrir_coordenadas_gps(d):
    d.get(URL_GPS)
    cerrar_cookies(d)
    quitar_anuncios(d)   # NUEVO: anuncios y capas fuera antes de tocar el formulario

    # Si WebGL falla en Selenium, mockeamos gl_map para que la web pueda rellenar los inputs
    d.execute_script("""
        if (typeof window.gl_map === 'undefined' || window.gl_map === null) {
            window.gl_map = { setCenter: function() {}, addControl: function() {}, scrollZoom: { disable: function() {} }, on: function() {} };
            window.gl_popup = { setHTML: function() { return this; }, addTo: function() { return this; } };
            window.gl_marker = { setLngLat: function() { return this; }, setPopup: function() { return this; }, addTo: function() { return this; }, getLngLat: function() { return { lat: 0, lng: 0 }; } };
            window.mapLoaded = 1;
        }
    """)


INTENTOS = 3   # NUEVO: veces que se prueba cada búsqueda antes de darla por fallida


def coordenadas_desde_direccion(direccion: str, localidad: str = "", provincia: str = ""):
    """NUEVO: prueba hasta INTENTOS veces, volviendo a cargar la página en cada intento.
    Por qué: la web falla a ratos (anuncios, respuestas lentas) y el mismo registro que hoy falla
    funciona al repetir la carga; con un fallo suelto se perdía el registro entero."""
    for intento in range(1, INTENTOS + 1):
        coords = _coordenadas_un_intento(direccion, localidad, provincia, ultimo=intento == INTENTOS)
        if coords:
            return coords
        if intento < INTENTOS:
            print(f"       reintento {intento + 1}/{INTENTOS} de la geolocalización...")
            time.sleep(2 * intento)
    return None


def _coordenadas_un_intento(direccion: str, localidad: str, provincia: str, ultimo: bool):
    # MODIFICADO: abrir la web, cerrar cookies y simular el mapa se hace ahora con abrir_coordenadas_gps().
    # Por qué: ese mismo código lo necesita también la búsqueda del CP. El scraping no cambia.
    d = get_driver()
    texto = ", ".join(p for p in [direccion, localidad, provincia, "España"] if p)

    try:
        abrir_coordenadas_gps(d)

        caja = WebDriverWait(d, ESPERA).until(EC.visibility_of_element_located((By.ID, "address")))
        caja.clear()
        caja.send_keys(texto)
        quitar_anuncios(d)   # NUEVO: por si ha salido un anuncio mientras se escribía
        # Se vacía la latitud: así, cuando vuelva a tener un valor, es la respuesta a ESTA búsqueda
        d.execute_script("document.getElementById('latitude').value = '';")

        # Botón específico de búsqueda por dirección
        boton = WebDriverWait(d, ESPERA).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "button[onclick='codeAddress()']"))
        )
        d.execute_script("arguments[0].click();", boton)

        # Esperar a que la latitud tenga valor y no sea la de Nueva York (valor inicial de la web)
        def coordenadas_listas(driver_):
            val = driver_.find_element(By.ID, "latitude").get_attribute("value")
            return val and val != LATITUD_POR_DEFECTO

        WebDriverWait(d, ESPERA).until(coordenadas_listas)
        # La web a veces corrige el punto justo después: se espera a que la latitud no cambie durante
        # 1 s (antes eran 4 s fijos)
        anterior = None
        for _ in range(8):
            actual = d.find_element(By.ID, "latitude").get_attribute("value")
            if actual == anterior:
                break
            anterior = actual
            time.sleep(1)

        lat = float(d.find_element(By.ID, "latitude").get_attribute("value").replace(",", "."))
        lon = float(d.find_element(By.ID, "longitude").get_attribute("value").replace(",", "."))
        return lat, lon

    except Exception as e:
        print(f"AVISO: No se pudo geolocalizar '{texto}': {type(e).__name__}: {str(e).strip()[:150]}")
        if ultimo:   # MODIFICADO: la captura solo en el último intento
            _captura_fallo(d, "la geolocalización")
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
    """Obtiene el CP de la dirección que muestra coordenadas-gps.com para (lat, lon). "" si no hay.
    NUEVO: si la web falla se prueba hasta INTENTOS veces volviendo a cargar la página. Si la web
    responde pero la dirección no trae CP no se reintenta (es la respuesta, no un fallo)."""
    for intento in range(1, INTENTOS + 1):
        cp = _cp_un_intento(lat, lon, ultimo=intento == INTENTOS)
        if cp is not None:
            return cp
        if intento < INTENTOS:
            print(f"       reintento {intento + 1}/{INTENTOS} del código postal...")
            time.sleep(2 * intento)
    return ""


def _cp_un_intento(lat: float, lon: float, ultimo: bool):
    """Un intento: devuelve el CP, "" si la dirección no trae CP, o None si la web ha fallado."""
    d = get_driver()
    try:
        abrir_coordenadas_gps(d)

        # Escribir las coordenadas en los campos del formulario "GD (grados decimales)"
        for campo, valor in [("latitude", lat), ("longitude", lon)]:
            caja = WebDriverWait(d, ESPERA).until(EC.visibility_of_element_located((By.ID, campo)))
            caja.clear()
            caja.send_keys(str(valor))
        quitar_anuncios(d)   # NUEVO: por si ha salido un anuncio mientras se escribía

        # Se vacía el campo de la dirección: así, cuando vuelva a tener texto, es la respuesta a
        # ESTAS coordenadas. Antes se comparaba con "New York, NY", pero la web pone
        # "New York, NY, USA", así que se leía la dirección por defecto sin esperar ("no trae CP")
        d.execute_script("document.getElementById('address').value = '';")

        # Botón "Obtener Dirección" de la parte de grados decimales
        boton = WebDriverWait(d, ESPERA).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "button[onclick='codeLatLng(1)']"))
        )
        d.execute_script("arguments[0].click();", boton)

        # Esperar a que la web escriba una dirección que no sea la de Nueva York
        def direccion_lista(driver_):
            val = driver_.find_element(By.ID, "address").get_attribute("value")
            return val and DIRECCION_POR_DEFECTO not in val

        WebDriverWait(d, ESPERA).until(direccion_lista)
        direccion = d.find_element(By.ID, "address").get_attribute("value")

    except Exception as e:   # la web no responde, no aparece el botón o no llega la dirección
        print(f"AVISO: No se pudo obtener CP para ({lat}, {lon}): {type(e).__name__}: {str(e).strip()[:150]}")
        if ultimo:   # MODIFICADO: la captura solo en el último intento
            _captura_fallo(d, "el código postal")
        return None   # MODIFICADO: None = fallo de la web (se reintenta); "" = sin CP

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