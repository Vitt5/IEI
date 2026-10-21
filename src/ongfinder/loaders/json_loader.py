import json
from pathlib import Path

from ongfinder.loaders.base import normalize


def load(path: Path):
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):  # {"ongs": [...]}
        data = next(iter(data.values()))
    if data and isinstance(data, list) and isinstance(data[0], dict):
        if "denominacion" in data[0] or "area_nombre" in data[0]:
            from ongfinder.wrappers.canarias import CanariasWrapper
            return CanariasWrapper(fuente_name=path.name).load(data)
    return [o for r in data if (o := normalize(r, path.name))]
