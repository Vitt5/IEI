import xml.etree.ElementTree as ET
from pathlib import Path

from ongfinder.loaders.base import normalize


def load(path: Path):
    path = Path(path)
    root = ET.parse(path).getroot()
    if root.tag == "registre_ongd" or root.find(".//entitat") is not None:
        from ongfinder.wrappers.catalunya import CatalunyaWrapper
        return CatalunyaWrapper(fuente_name=path.name).load(root)

    # Cada hijo directo del raíz es una ONG; sus subelementos y atributos son campos
    ongs = []
    for el in root:
        raw = dict(el.attrib)
        raw.update({c.tag: (c.text or "") for c in el})
        if o := normalize(raw, path.name):
            ongs.append(o)
    return ongs
