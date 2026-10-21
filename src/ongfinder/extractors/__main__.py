"""Uso: python -m ongfinder.extractors <cv|canarias> <fichero_origen> [salida.json]"""
import sys
from pathlib import Path

from ongfinder.extractors import EXTRACTORS, write_informe, write_json

DATA_DIR = Path(__file__).resolve().parents[3] / "data"


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in EXTRACTORS:
        print(__doc__)
        return 1
    fuente, origen = argv[0], Path(argv[1])
    destino = Path(argv[2]) if len(argv) > 2 else DATA_DIR / "extraidos" / f"{fuente}.json"
    res = EXTRACTORS[fuente](origen)
    write_json(res.records, destino)
    informe = destino.with_name(destino.stem + "_informe.json")
    write_informe(res, informe)
    inf = res.informe()
    print(f"{inf['total']} leídos | {inf['cargados']} cargados ({inf['reparados']} con reparaciones) "
          f"| {inf['rechazados']} rechazados\n  JSON: {destino}\n  Informe: {informe}")
    for titulo, clave in (("Reparaciones", "reparaciones_por_motivo"), ("Rechazos", "rechazos_por_motivo")):
        for motivo, n in sorted(inf[clave].items(), key=lambda kv: -kv[1]):
            print(f"  {titulo}: {n:5d}  {motivo if len(motivo) < 90 else motivo[:87] + '...'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
