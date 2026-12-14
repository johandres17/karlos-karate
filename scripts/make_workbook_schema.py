from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "docs" / "karlos_workbook_schema.json"
COMMON_FIELDS = ("stance", "context", "outcome", "sanction", "reason")
PROTOCOL_RULE = (
    "The sheet events has the fixed columns listed here, ending with recorded_at. After recorded_at come the columns "
    "of the sport, in the order in which the sport package lists them: one for each field that the sport records "
    "and that is not one of the common fields (stance, context, outcome, sanction, reason), then one for each "
    "question of the sport that is not already there. After them, in the alphabetical order of their field keys, "
    "come the fields stored by an earlier version of the program that hold a value in at least one record. A column "
    "name is the field key in lower case with every run of other characters than a-z and 0-9 replaced by _; a "
    "question q:<id> gives q_<identifier>; a name already used gets _2, _3 and so on. These columns hold text, are "
    "recorded, have no unit, and dictionary.source gives the original field key, which the program uses to read "
    "the column back. For a Studio protocol (sport custom) the columns are those of its questions.")


def isolate() -> None:
    home = tempfile.mkdtemp(prefix="karlos_home_")
    os.environ["HOME"] = home
    os.environ["USERPROFILE"] = home
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6 import QtCore

    folder = tempfile.mkdtemp(prefix="karlos_settings_")
    real = QtCore.QSettings

    class Isolated(real):
        def __init__(self, *args, **kwargs):
            if len(args) >= 2 and isinstance(args[0], str) and isinstance(args[1], str):
                path = os.path.join(folder, f"{args[0]}__{args[1]}.ini")
                super().__init__(path, real.Format.IniFormat, *args[2:], **kwargs)
            else:
                super().__init__(*args, **kwargs)

    QtCore.QSettings = Isolated
    for application in ("KarlosAnnotator", "KarlosKarate", "Karlos"):
        Isolated("Karlitos", application).setValue("i18n/language", "en")


def column(c, template=None) -> dict:
    out = {"name": c.nombre, "type": c.tipo, "unit": c.unidad, "origin": c.origen,
           "description": c.descripcion, "values": c.valores}
    if template is not None and ("{" in template.descripcion or "{" in template.valores):
        out["sport_dependent"] = True
    return out


def schema() -> dict:
    from karlos_core import catalogo
    from karlos_ediciones import karlos
    from karlos_salidas import esquema_libro as e

    open_columns = {n for n, _d, field in e.BOUT_INFO if field}
    sheets = []
    for sheet, columns in e.BASE.items():
        listed = []
        for c in columns:
            item = column(c, c)
            if sheet == "bouts" and c.nombre in open_columns:
                item["codebook_open"] = True
            listed.append(item)
        sheets.append({"name": sheet, "columns": listed})
    state = catalogo.CATALOGO.estado()
    sports = {}
    try:
        for ident, _factory in karlos.EDICION.deportes:
            package = catalogo.establecer(ident)
            resolved, names = e.construir(package, [])
            fixed = {c.nombre for c in e.BASE["events"]}
            dependent = {}
            for sheet, columns in resolved.items():
                for c, template in zip(columns, e.BASE[sheet]):
                    if "{" in template.descripcion or "{" in template.valores:
                        dependent.setdefault(sheet, []).append(
                            {"name": c.nombre, "description": c.descripcion, "values": c.valores})
            extras = [{"name": c.nombre, "source": c.fuente, "description": c.descripcion, "values": c.valores}
                      for c in resolved["events"] if c.nombre not in fixed]
            sports[ident] = {"competitors": {"A": package.competidores[0].etiqueta,
                                             "B": package.competidores[1].etiqueta},
                             "protocol_columns": extras, "sport_dependent_columns": dependent}
    finally:
        catalogo.CATALOGO.reponer(state)
    return {
        "file_format": e.FORMATO,
        "schema_version": e.VERSION,
        "types": list(e.TIPOS),
        "origins": list(e.ORIGENES),
        "sheets": sheets,
        "protocol_columns": {"after": "recorded_at", "type": "text", "origin": "recorded", "unit": "",
                             "common_fields": list(COMMON_FIELDS), "rule": PROTOCOL_RULE},
        "sports": sports,
    }


def text() -> str:
    return json.dumps(schema(), ensure_ascii=False, indent=1) + "\n"


def main() -> None:
    isolate()
    sys.path.insert(0, str(ROOT / "src"))
    from karlos_ediciones import karlos

    karlos.poner_en_marcha()
    content = text()
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else TARGET
    target.write_text(content, encoding="utf-8")
    print(f"{target}: {len(json.loads(content)['sheets'])} sheets")


if __name__ == "__main__":
    main()
