from ongfinder.extractors import canarias_extractor, catalunya_extractor, cv_extractor
from ongfinder.extractors.common import Extraction, load_records, write_informe, write_json

EXTRACTORS = {
    "cv": cv_extractor.extract,
    "canarias": canarias_extractor.extract,
    "catalunya": catalunya_extractor.extract,
}

__all__ = ["EXTRACTORS", "Extraction", "load_records", "write_informe", "write_json"]
