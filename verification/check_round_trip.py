from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ["athlete", "category", "subcategory", "technique", "level", "score", "f_start", "f_end", "notes"]
EXTRA = ["stance", "action_type", "contact", "sanction", "reason"]
SPORT_FIELDS = ["round", "q:Sidedness", "limb", "ring_zone", "q:Leg Zone"]
VOLATILE = {"exported_at"}
PROGRAM = {"exported_at", "program", "program_build"}
LOADED: dict = {}


def exporter():
    if "module" not in LOADED:
        spec = importlib.util.spec_from_file_location("export_example_workbooks",
                                                      ROOT / "scripts" / "export_example_workbooks.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        LOADED["module"] = module
    return LOADED["module"]


def cells(path: Path, skip: set[str]) -> dict:
    wb = load_workbook(path)
    out = {"sheets": wb.sheetnames}
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            if ws.title == "about" and row[0].value in skip:
                out[(ws.title, row[0].coordinate)] = (row[0].value, "")
                continue
            for cell in row:
                if cell.value is not None:
                    out[(ws.title, cell.coordinate)] = (cell.value, cell.number_format)
    wb.close()
    return out


def differences(one: Path, other: Path, skip: set[str]) -> list:
    a, b = cells(one, skip), cells(other, skip)
    return [(k, a.get(k), b.get(k)) for k in sorted(set(a) | set(b), key=str) if a.get(k) != b.get(k)]


def first_row(path: Path, sheet: str) -> list:
    wb = load_workbook(path, read_only=True)
    rows = list(wb[sheet].iter_rows(values_only=True))
    wb.close()
    return rows


def about_of(path: Path) -> dict:
    return {row[0]: row[1] for row in first_row(path, "about")[1:]}


def fps_of(path: Path) -> float:
    rows = first_row(path, "bouts")
    return float(dict(zip(rows[0], rows[1]))["fps"])


def text(value) -> str:
    return "" if value is None else str(value)


def bout_fields(stored: dict, header: dict) -> tuple[int, int, list]:
    from karlos_salidas.esquema_libro import CLAVES_BOUT_INFO

    pairs = []
    info, back = dict(stored.get("bout_info") or {}), header["bout_info"]
    for key in ("bout_id", "tatami") + CLAVES_BOUT_INFO:
        pairs.append((f"bout_info.{key}", text(info.get(key)), text(back.get(key))))
    pairs.append(("analysis", info.get("analysis") or "complete", back.get("analysis")))
    for key in ("fight_start", "fight_end", "evaluator_id", "occasion"):
        pairs.append((key, stored.get(key), header[key]))
    pairs.append(("video", Path(stored.get("video_path") or "").name, header["video"]))
    pairs.append(("rounds of the bout", [{"asalto": r["asalto"], "inicio": r.get("inicio"), "fin": r.get("fin")}
                                         for r in stored.get("asaltos") or []], header["asaltos"]))
    own = stored.get("asaltos_por_atleta") or {}
    pairs.append(("athletes with their own rounds", sorted(own), sorted(header["asaltos_por_atleta"])))
    for code, rounds in own.items():
        pairs.append((f"rounds of {code}", [{"asalto": r["asalto"], "inicio": r.get("inicio"), "fin": r.get("fin")}
                                            for r in rounds], header["asaltos_por_atleta"].get(code)))
    phases = [{"fotograma": m["fotograma"], "fase": m["fase"], "atleta": m.get("atleta", "")}
              for m in stored.get("fases") or []]
    pairs.append(("phase marks", phases, header["fases"] or []))
    kept = sum(1 for _n, a, b in pairs if a == b)
    return len(pairs), kept, [(n, a, b) for n, a, b in pairs if a != b]


def check_record(session_path: Path, stored_workbook: Path, sport_fields=()) -> dict:
    from karlos_core import catalogo
    from karlos_core.controllers.session_manager import SessionManager
    from karlos_core.utils.merge_utils import migrate_legacy_combined_levels

    module = exporter()
    stored = json.loads(session_path.read_text(encoding="utf-8"))
    fps = fps_of(stored_workbook)
    asked = len(module.QUESTIONS)
    with tempfile.TemporaryDirectory() as tmp:
        first = Path(tmp) / "first.xlsx"
        second = Path(tmp) / "second.xlsx"
        written = module.export(session_path, first, fps)
        libro = catalogo.activo().salidas().libro_del_combate()
        header, read_back = libro.leer(first)
        again = libro.preparar(read_back, bout_info=header["bout_info"], video=header["video"], fps=header["fps"],
                               fight_start=header["fight_start"], fight_end=header["fight_end"],
                               evaluator_id=header["evaluator_id"], occasion=header["occasion"],
                               session_key=header["session_key"], asaltos=header["asaltos"],
                               asaltos_por_atleta=header["asaltos_por_atleta"], fases=header["fases"],
                               hueco_s=header["hueco_s"], derivar=header["derivar"],
                               passed_validation=header["passed_validation"])
        libro.crear([again]).save(second)
        export_again = differences(first, second, VOLATILE)
        against_stored = differences(first, stored_workbook, PROGRAM)
    rows = [SessionManager.annotation_from_dict(a) for a in stored["annotations"]]
    migrated = migrate_legacy_combined_levels(rows)

    def order(a):
        return a.f_start, a.f_end, a.athlete

    before, after = sorted(rows, key=order), sorted(read_back, key=order)
    assert len(before) == len(after)
    preserved, mismatches = 0, []
    fields = list(SPORT_FIELDS) + [f for f in sport_fields if f not in SPORT_FIELDS]
    others = sorted({k for a in before for k, v in (a.sport_specific_data or {}).items()
                     if v not in ("", None) and k not in EXTRA and k not in fields and k != "sequence_id"})
    sport = {field: [0, 0] for field in fields + others}
    for o, r in zip(before, after):
        for field in FIELDS:
            a, b = text(getattr(o, field)), text(getattr(r, field))
            preserved += a == b
            if a != b:
                mismatches.append((field, o.f_start, a, b))
        for key in EXTRA:
            a, b = text((o.sport_specific_data or {}).get(key)), text((r.sport_specific_data or {}).get(key))
            preserved += a == b
            if a != b:
                mismatches.append((key, o.f_start, a, b))
        for field in sport:
            if field == "round":
                a, b = int(o.round or 0), int(r.round or 0)
            else:
                a = text((o.sport_specific_data or {}).get(field))
                b = text((r.sport_specific_data or {}).get(field))
            if not a:
                continue
            sport[field][1] += 1
            sport[field][0] += a == b
            if a != b:
                mismatches.append((field, o.f_start, a, b))
    total, kept, bout_mismatches = bout_fields(stored, header)
    return {"rows": len(before), "fields": len(before) * (len(FIELDS) + len(EXTRA)), "preserved": preserved,
            "mismatches": [list(map(str, m)) for m in mismatches[:20]],
            "levels_migrated_before_export": migrated,
            "bout_fields": total, "bout_fields_preserved": kept,
            "bout_mismatches": [list(map(str, m)) for m in bout_mismatches[:20]],
            "sport_fields": {field: {"with_a_value": n, "read_back": k} for field, (k, n) in sport.items() if n},
            "written": bool(written), "questions": module.QUESTIONS[asked:],
            "export_again_differences": [list(map(str, d)) for d in export_again[:20]],
            "same_as_export_again": not export_again,
            "stored_differences": [list(map(str, d)) for d in against_stored[:20]],
            "same_as_stored": not against_stored,
            "stored_program": about_of(stored_workbook).get("program"), "fps": fps}


def complete(result: dict) -> bool:
    return (result["preserved"] == result["fields"] and result["bout_fields_preserved"] == result["bout_fields"]
            and all(f["read_back"] == f["with_a_value"] for f in result["sport_fields"].values())
            and result["same_as_export_again"] and result["same_as_stored"] and result["written"]
            and not result["questions"])


def print_record(name: str, r: dict, indent: str = "") -> None:
    print(f"{indent}{name}: {r['preserved']}/{r['fields']} fields preserved in {r['rows']} rows; "
          f"{r['bout_fields_preserved']}/{r['bout_fields']} bout and round fields; "
          f"exported again cell by cell, exported_at apart: {r['same_as_export_again']}; "
          f"same as the stored workbook ({r['stored_program']}), exported_at, program and program_build apart: "
          f"{r['same_as_stored']}")
    for field, c in r["sport_fields"].items():
        print(f"{indent}   {field}: {c['read_back']}/{c['with_a_value']} read back")
    for item in r["mismatches"] + r["bout_mismatches"] + r["export_again_differences"] + r["stored_differences"]:
        print(f"{indent}   {item}")
    if r["questions"]:
        print(f"{indent}   questions or warnings of the program: {r['questions']}")


def main():
    data = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "examples" / "illustrative_bout"
    module = exporter()
    module.isolate()
    module.start()
    records = {}
    for session in sorted(data.glob("*.karlos")):
        records[session.stem.split("_bout_", 1)[-1]] = check_record(session, session.with_suffix(".xlsx"))
    total = sum(r["fields"] for r in records.values())
    kept = sum(r["preserved"] for r in records.values())
    bout_total = sum(r["bout_fields"] for r in records.values())
    bout_kept = sum(r["bout_fields_preserved"] for r in records.values())
    for name, r in records.items():
        print_record(name, r)
    print(f"total: {kept}/{total} fields preserved; {bout_kept}/{bout_total} bout and round fields preserved")
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps({"records": records, "fields": total, "preserved": kept,
                                                 "bout_fields": bout_total, "bout_fields_preserved": bout_kept},
                                                indent=1, default=str), encoding="utf-8")
    sys.exit(0 if records and all(complete(r) for r in records.values()) else 1)


if __name__ == "__main__":
    main()
