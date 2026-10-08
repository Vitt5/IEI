import requests

NOMINATIM = "https://nominatim.openstreetmap.org/reverse"


def reverse_geocode(lat: float, lon: float) -> dict:
    """Geolocalización inversa vía Nominatim (API pública, respetar 1 req/s)."""
    r = requests.get(NOMINATIM, params={"lat": lat, "lon": lon, "format": "jsonv2"},
                     headers={"User-Agent": "IEI-ONG-Finder/0.1"}, timeout=10)
    r.raise_for_status()
    return r.json()
