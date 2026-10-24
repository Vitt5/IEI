import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from ongfinder.api.main import app  # noqa: E402
from ongfinder.wrappers import canarias_app, catalunya_app, cv_app  # noqa: E402

RUTAS = {"/api/ambitos", "/api/entidades", "/api/entidades/mapa",
         "/api/carga/fuentes", "/api/carga", "/api/almacen"}


def test_rutas_declaradas():
    assert RUTAS <= set(app.openapi()["paths"])


def test_carga_fuentes():
    resp = TestClient(app).get("/api/carga/fuentes")
    assert resp.status_code == 200
    assert set(resp.json()) == {"cv", "canarias", "catalunya"}


def test_ambitos_disponibles():
    resp = TestClient(app).get("/api/ambitos")
    assert resp.status_code == 200
    assert len(resp.json()) == 12


def test_wrapper_cv():
    client = TestClient(cv_app)
    resp = client.get("/entidades?limit=5")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 5
    assert "nombre" in data[0]


def test_wrapper_canarias():
    client = TestClient(canarias_app)
    resp = client.get("/entidades?limit=5")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 5
    assert "denominacion" in data[0]


def test_wrapper_catalunya():
    client = TestClient(catalunya_app)
    resp = client.get("/entidades?limit=5")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 5
    assert "nom_de_l_entitat" in data[0]
