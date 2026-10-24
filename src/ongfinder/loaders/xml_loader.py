import xml.etree.ElementTree as ET
from pathlib import Path

from ongfinder.loaders.base import normalize


def load(path: Path):
    path = Path(path)
    root = ET.parse(path).getroot()
    # Cada hijo directo del raíz es una entidad; sus subelementos y atributos son campos
    ongs = []
    for el in root:
        raw = dict(el.attrib)
        raw.update({c.tag: (c.text or "") for c in el})
        if o := normalize(raw):
            ongs.append(o)
    return ongs
