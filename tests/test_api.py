import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from ongfinder.api.main import app  # noqa: E402

RUTAS = {"/api/ambitos", "/api/entidades", "/api/entidades/mapa",
         "/api/carga/fuentes", "/api/carga", "/api/almacen"}


def test_rutas_declaradas():
    assert RUTAS <= set(app.openapi()["paths"])


def test_pendientes_devuelven_501():
    assert TestClient(app).get("/api/entidades").status_code == 501
