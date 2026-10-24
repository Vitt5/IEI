import json
from pathlib import Path

from ongfinder.loaders.base import normalize


def load(path: Path):
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):  # {"ongs": [...]}
        data = next(iter(data.values()))
    return [o for r in data if (o := normalize(r))]
