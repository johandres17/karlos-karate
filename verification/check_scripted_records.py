from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAVIGATION = {"contra", "otra_accion", "parada", "otra", "falta", "golpe", "patada", "rodilla", "defensa"}
SPORTS = {"taekwondo": "taekwondo", "boxing": "box", "kickboxing": "kickboxing", "custom": "custom"}
OUTCOME_KEY = {"taekwondo": lambda value: value, "boxing": str.capitalize, "kickboxing": str.capitalize,
               "custom": lambda value: value}
RECORDS = ("combined", "time_motion", "technical_tactical")
EXTRA_RECORDS = ("gam_jeom",)
FIELD_OF_PREFIX = {"T": "action_type", "D": "action_type", "F": "subcategory", "K": "technique", "L": "stance",
                   "S": "q:Sidedness", "Z": "target", "M": "limb", "R": "contact", "A": "sanction",
                   "P": "technique", "Mot": "reason", "RZ": "ring_zone", "LZ": "q:Leg Zone"}


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def protocol_options(protocol: dict) -> tuple[dict, list[str]]:
    options = {}
    for index, level in enumerate(protocol["levels"]):
        field = "technique" if index == 0 else f"q:{level['id']}"
        for option in level["options"]:
            options[f"{level['id']}={option['id']}"] = (field, option["label"])
    return options, [f"q:{level['id']}" for level in protocol["levels"][1:]]


def expected_of(key: str, options: dict, outcome_key):
    if key in NAVIGATION or key == "descartar" and options:
        return None
    if key in options:
        return options[key]
    if key == "no_ident":
        return ("technique", "Unidentifiable")
    if key == "bloqueo":
        return ("action_type", "Block")
    prefix, _, value = key.partition(":")
    if prefix == "FF":
        return None
    if prefix == "R":
        value = outcome_key(value)
    field = FIELD_OF_PREFIX.get(prefix)
    if field is None:
        return ("unknown key", key)
    if prefix == "P":
        value = f"Referee Stop - {value}"
    return (field, value)


def stored_value(row: dict, field: str) -> str:
    data = row.get("sport_specific_data") or {}
    if field in ("technique", "subcategory"):
        return str(row.get(field) or "")
    if field == "limb":
        return str(data.get("limb") or row.get("level") or "")
    return str(data.get(field) or "")


def expected_frames(script: dict) -> list[tuple[int, int | None]]:
    return [(entry["onset"], entry.get("offset")) for entry in script["entries"]]


def check_entry(data: Path, name: str, options: dict, outcome_key) -> dict:
    script = json.loads((data / f"scripted_bout_{name}_script.json").read_text(encoding="utf-8"))
    session = json.loads((data / f"scripted_bout_{name}.karlos").read_text(encoding="utf-8"))
    rows = [row for row in session["annotations"] if not str(row.get("notes") or "").startswith("Auto:")]
    result = {"entries": len(script["entries"]), "entries_with_a_row": 0, "answers": 0, "found": 0,
              "differences": []}
    for entry, (onset, offset) in zip(script["entries"], expected_frames(script)):
        mine = [row for row in rows if row["athlete"] == entry["athlete"] and row["f_start"] == onset]
        if entry["kind"] == "phase":
            mine = [row for row in mine if row["category"] == "PHASE"]
        if offset is not None:
            mine = [row for row in mine if row["f_end"] == offset]
        if len(mine) != 1:
            result["differences"].append(("no row at the frames of the entry", entry["athlete"], entry["kind"],
                                          entry["onset"], len(mine)))
            continue
        result["entries_with_a_row"] += 1
        row = mine[0]
        if entry["kind"] == "phase":
            pairs = [("technique", entry["answers"][0])]
        else:
            pairs = [pair for pair in (expected_of(key, options, outcome_key) for key in entry["answers"]) if pair]
        for field, value in pairs:
            result["answers"] += 1
            if stored_value(row, field) == value:
                result["found"] += 1
            else:
                result["differences"].append((field, entry["athlete"], entry["onset"], value,
                                              stored_value(row, field)))
    return result


def protocol_of(workbook: Path) -> dict | None:
    from openpyxl import load_workbook

    wb = load_workbook(workbook, read_only=True)
    lines = [row for row in wb["protocol"].iter_rows(min_row=2, values_only=True) if row[0] is not None]
    wb.close()
    if not lines:
        return None
    return json.loads("\n".join(line or "" for _n, line in sorted(lines)))


def gam_jeom_rows(workbook: Path) -> dict:
    from openpyxl import load_workbook

    wb = load_workbook(workbook, read_only=True)
    rows = list(wb["events"].iter_rows(values_only=True))
    wb.close()
    counts = Counter()
    for row in rows[1:]:
        r = dict(zip(rows[0], row))
        if r["category"] == "REFEREE STOP" and "gam-jeom" in str(r["action"] or "").lower():
            counts[r["action"]] += 1
    return dict(counts)


def totals_of(names, entry, trip, values) -> dict:
    return {"entries": sum(entry[n]["entries"] for n in names),
            "entries_with_a_row": sum(entry[n]["entries_with_a_row"] for n in names),
            "answers": sum(entry[n]["answers"] for n in names),
            "answers_found": sum(entry[n]["found"] for n in names),
            "fields": sum(trip[n]["fields"] for n in names),
            "fields_preserved": sum(trip[n]["preserved"] for n in names),
            "bout_fields": sum(trip[n]["bout_fields"] for n in names),
            "bout_fields_preserved": sum(trip[n]["bout_fields_preserved"] for n in names),
            "sport_fields": sum(c["with_a_value"] for n in names for c in trip[n]["sport_fields"].values()),
            "sport_fields_read_back": sum(c["read_back"] for n in names for c in trip[n]["sport_fields"].values()),
            "values": sum(values[n]["checks"] for n in names),
            "values_reproduced": sum(values[n]["reproduced"] for n in names)}


def line_of(t: dict) -> str:
    return (f"{t['entries_with_a_row']}/{t['entries']} entries; {t['answers_found']}/{t['answers']} answers; "
            f"{t['fields_preserved']}/{t['fields']} fields; {t['bout_fields_preserved']}/{t['bout_fields']} bout and "
            f"round fields; {t['sport_fields_read_back']}/{t['sport_fields']} sport fields; "
            f"{t['values_reproduced']}/{t['values']} values")


def main():
    protocol_path = None
    if "--protocol" in sys.argv:
        at = sys.argv.index("--protocol")
        protocol_path = Path(sys.argv[at + 1])
        del sys.argv[at:at + 2]
    if len(sys.argv) < 3 or sys.argv[1] not in SPORTS:
        sys.exit("usage: python check_scripted_records.py taekwondo|boxing|kickboxing|custom DATA_DIR [RESULT.json] "
                 "[--protocol PROTOCOL.json]")
    sport = sys.argv[1]
    data = Path(sys.argv[2]).resolve()
    trip_module = load("check_round_trip")
    calculations = load("check_calculations")
    module = trip_module.exporter()
    module.isolate()
    module.start()
    options, sport_fields = {}, []
    if sport == "custom":
        protocol = (json.loads(protocol_path.read_text(encoding="utf-8")) if protocol_path
                    else protocol_of(data / "scripted_bout_combined.xlsx"))
        options, sport_fields = protocol_options(protocol)
    names = [n for n in RECORDS + EXTRA_RECORDS if (data / f"scripted_bout_{n}.karlos").exists()]
    entry = {n: check_entry(data, n, options, OUTCOME_KEY[sport]) for n in names}
    trip = {n: trip_module.check_record(data / f"scripted_bout_{n}.karlos", data / f"scripted_bout_{n}.xlsx",
                                        sport_fields) for n in names}
    values = {n: calculations.recalculate(data / f"scripted_bout_{n}.xlsx") for n in names}
    gam_jeom = {n: gam_jeom_rows(data / f"scripted_bout_{n}.xlsx") for n in names} if sport == "taekwondo" else {}

    print("entry (scripted answers found in the row of the session file)")
    for n, r in entry.items():
        print(f"  {n}: {r['entries_with_a_row']}/{r['entries']} entries with one row at their frames; "
              f"{r['found']}/{r['answers']} answers found")
        for d in r["differences"][:12]:
            print("     ", d)
    print("round trip (session file, workbook written, workbook read back and written again)")
    for n, r in trip.items():
        trip_module.print_record(n, r, "  ")
    print("calculations (recalculated from the workbook alone, separately from the program)")
    calculations.report([values[n] for n in names], "  ")
    for n, counts in gam_jeom.items():
        print(f"gam-jeom rows in {n}: {counts}")
    main_names = [n for n in names if n in RECORDS]
    extra_names = [n for n in names if n in EXTRA_RECORDS]
    totals = totals_of(main_names, entry, trip, values)
    print(f"total ({', '.join(main_names)}): {line_of(totals)}")
    extra = totals_of(extra_names, entry, trip, values) if extra_names else None
    if extra:
        print(f"total ({', '.join(extra_names)}): {line_of(extra)}")
    if len(sys.argv) > 3:
        Path(sys.argv[3]).write_text(json.dumps({"sport": sport, "entry": entry, "round_trip": trip,
                                                 "calculations": values, "gam_jeom_rows": gam_jeom,
                                                 "totals": totals, "totals_extra_records": extra},
                                                indent=1, default=str), encoding="utf-8")
    done = all(r["entries_with_a_row"] == r["entries"] and r["found"] == r["answers"] for r in entry.values())
    done = done and all(trip_module.complete(r) for r in trip.values())
    done = done and all(r["checks"] and r["reproduced"] == r["checks"] for r in values.values())
    sys.exit(0 if done else 1)


if __name__ == "__main__":
    main()
