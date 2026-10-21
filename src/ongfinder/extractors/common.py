import json
from dataclasses import dataclass, field
from pathlib import Path

AMBITOS = (
    "MAYORES", "DISCAPACIDAD", "SALUD_MENTAL", "INFANCIA_Y_JUVENTUD", "MUJER", "MIGRACION",
    "INCLUSION_SOCIAL", "EDUCACION_Y_FORMACION", "EMPLEO_E_INSERCION_LABORAL",
    "SALUD_Y_ATENCION_SOCIOSANITARIA", "VOLUNTARIADO_Y_PARTICIPACION_COMUNITARIA",
    "CULTURA_Y_DESARROLLO_COMUNITARIO",
)

# Campos de cada registro del JSON (esquema global: Entidad + Localidad + Provincia).
# Los códigos (cod_entidad, L.codigo, P.codigo) los asigna la BD (auto incremental).
CAMPOS = ("nombre", "ambito", "direccion", "codigo_postal", "longitud", "latitud",
          "descripcion", "contacto", "url", "localidad", "provincia", "fuente")


@dataclass
class Extraction:
    """Resultado de un extractor: registros cargables + informe de errores (rechazados y reparados)."""
    fuente: str = ""
    total: int = 0                                      # registros leídos de la fuente
    pendientes: list = field(default_factory=list)      # (fila, registro) tras el mapping, aún sin validar
    records: list[dict] = field(default_factory=list)   # registros ya validados
    rejected: list[dict] = field(default_factory=list)  # no se cargan
    repaired: list[dict] = field(default_factory=list)  # se cargan, pero con algún campo corregido

    def add(self, fila: int, record: dict) -> None:
        self.pendientes.append((fila, record))

    def reject(self, fila: int, motivo: str, origen=None, detalle: str = "") -> None:
        self.rejected.append({"fila": fila, "motivo": motivo, "detalle": detalle, "origen": origen})

    def repair(self, fila: int, record: dict, campo: str, antes, despues, motivo: str) -> None:
        self.repaired.append({"fila": fila, "nombre": record["nombre"], "campo": campo,
                              "antes": antes, "despues": despues, "motivo": motivo})

    def informe(self) -> dict:
        def por_motivo(items):
            c: dict[str, int] = {}
            for i in items:
                c[i["motivo"]] = c.get(i["motivo"], 0) + 1
            return c
        return {
            "fuente": self.fuente, "total": self.total, "cargados": len(self.records),
            "reparados": len({r["fila"] for r in self.repaired}), "rechazados": len(self.rejected),
            "reparaciones_por_motivo": por_motivo(self.repaired),
            "rechazos_por_motivo": por_motivo(self.rejected),
            "detalle_reparados": self.repaired, "detalle_rechazados": self.rejected,
        }


def clean(v) -> str:
    """Texto limpio; los valores vacíos de la fuente ('_U', '-') pasan a ''."""
    v = "" if v is None else str(v).strip()
    return "" if v in ("_U", "-") else v


def make_record(**kw) -> dict:
    assert kw["ambito"] in AMBITOS, kw["ambito"]
    return {c: kw.get(c, "" if c not in ("longitud", "latitud") else None) for c in CAMPOS}


def write_json(records: list[dict], path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)


def write_informe(out: Extraction, path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out.informe(), f, ensure_ascii=False, indent=2)


def load_records(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)
