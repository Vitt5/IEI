"""Wrappers: cada fuente se expone como una API REST (JSON) con su esquema de origen.
Los extractores consumirán estas APIs en lugar de leer los ficheros directamente."""
from ongfinder.wrappers.canarias_wrapper import app as canarias_app
from ongfinder.wrappers.catalunya_wrapper import app as catalunya_app
from ongfinder.wrappers.cv_wrapper import app as cv_app

__all__ = ["canarias_app", "catalunya_app", "cv_app"]
from ongfinder.wrappers.canarias_wrapper import app as canarias_app
from ongfinder.wrappers.catalunya_wrapper import app as catalunya_app
from ongfinder.wrappers.cv_wrapper import app as cv_app

__all__ = ["canarias_app", "catalunya_app", "cv_app"]

