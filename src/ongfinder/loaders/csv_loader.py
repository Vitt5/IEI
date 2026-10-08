import csv
from pathlib import Path

from ongfinder.loaders.base import normalize


def load(path: Path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f)
        return [o for r in rows if (o := normalize(r, path.name))]
