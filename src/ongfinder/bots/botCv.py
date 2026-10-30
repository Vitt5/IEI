import json
import re
import time

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.options import Options


URL = "https://nominatim.openstreetmap.org/reverse?format=json&lat={lat}&lon={lon}&zoom=18&addressdetails=1"
PREFIJOS_CV = ("03", "12", "46")  # Alicante, Castellón, Valencia

def codigo_postal(driver, latitud: float, longitud: float) -> str:
    driver.get(URL.format(lat=latitud, lon=longitud))
    texto = driver.find_element(By.TAG_NAME, "body").text   # el navegador muestra el JSON como texto
    try:
        cp = json.loads(texto)["address"]["postcode"]
    except (ValueError, KeyError):                          # JSON roto o sin postcode
        return ""
    # Si el punto cae en otra región, el dato no vale
    return cp if re.fullmatch(r"\d{5}", cp) and cp.startswith(PREFIJOS_CV) else ""


def completar_cp(registros: list[dict]) -> list[dict]:
    opciones = Options()
    opciones.set_preference("devtools.jsonview.enabled", False)   # muestra el JSON como texto plano
    driver = webdriver.Firefox(options=opciones)
        
    try:
        for r in registros:
            if r["codigo_postal"] or r["latitud"] is None or r["longitud"] is None:
                continue
            r["codigo_postal"] = codigo_postal(driver, r["latitud"], r["longitud"]) #llamas a la funcion de arriba le pasas el driver y las coordenadas 
            time.sleep(1.2) #para que no bloquee el servicio

    finally:
        driver.quit()               
    return registros