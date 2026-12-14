from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "docs" / "karlos_workbook_schema.json"
MISSING_MARKS = ("#N/A", "#N/A N/A", "#NA", "-1.#IND", "-1.#QNAN", "-NaN", "-nan", "1.#IND", "1.#QNAN", "<NA>", "N/A",
                 "NA", "NULL", "NaN", "None", "n/a", "nan", "null")
FRAMES = {"events": ("start_frame", "end_frame"), "rounds": ("start_frame", "end_frame"),
          "tm_intervals": ("start_frame", "end_frame")}
TIMES = {"events": (("start_frame", "start_s"),),
         "rounds": (("start_frame", "start_s"), ("end_frame", "end_s")),
         "tm_intervals": (("start_frame", "start_s"), ("end_frame", "end_s"))}
SHOWN = 5


def identifier(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", key.lower()).strip("_") or "field"


def column_name(key: str) -> str:
    return "q_" + identifier(key[2:]) if key.startswith("q:") else identifier(key)


class Report:
    def __init__(self, path: Path):
        self.path = path
        self.checks: dict[str, list] = {}
        self.warnings: list[str] = []

    def item(self, name: str, ok: bool, detail=None) -> None:
        entry = self.checks.setdefault(name, [0, []])
        entry[0] += 1
        if not ok:
            entry[1].append(detail)

    def failed(self) -> int:
        return sum(1 for _n, failures in self.checks.values() if failures)

    def as_dict(self) -> dict:
        return {"workbook": str(self.path), "checks": {name: {"examined": n, "failures": [str(f) for f in failures]}
                                                       for name, (n, failures) in self.checks.items()},
                "warnings": self.warnings}


def schema_of(path: Path = SCHEMA) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_sheet(ws) -> tuple[list, list[tuple[int, dict, dict]]]:
    rows = list(ws.iter_rows())
    if not rows:
        return [], []
    header = [cell.value for cell in rows[0]]
    body = []
    for number, row in enumerate(rows[1:], 2):
        values = {name: cell.value for name, cell in zip(header, row)}
        if all(v is None for v in values.values()):
            continue
        body.append((number, values, {name: cell for name, cell in zip(header, row)}))
    return header, body


def type_ok(value, kind: str) -> bool:
    if value is None:
        return True
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if kind == "text":
        return isinstance(value, str)
    if kind == "datetime":
        if not isinstance(value, str):
            return False
        try:
            datetime.fromisoformat(value)
        except ValueError:
            return False
        return True
    return False


def enumeration(values: str) -> list[str] | None:
    if not values or values.startswith("codebook: ") or values.startswith("bouts: "):
        return None
    return [v.strip() for v in values.split(",")]


def allowed(value, items: list[str]) -> bool:
    text = str(value)
    for item in items:
        if "<" in item:
            if text.startswith(item.split("<", 1)[0]) and len(text) > len(item.split("<", 1)[0]):
                return True
        elif text == item:
            return True
    return False


def check(path: Path, schema: dict | None = None) -> Report:
    schema = schema or schema_of()
    report = Report(path)
    try:
        wb = load_workbook(path, data_only=False)
    except Exception as exc:
        report.item("file opens as a workbook", False, f"{type(exc).__name__}: {exc}")
        return report
    report.item("file opens as a workbook", True)
    expected_sheets = [s["name"] for s in schema["sheets"]]
    base = {s["name"]: s["columns"] for s in schema["sheets"]}
    report.item("sheets and their order", wb.sheetnames == expected_sheets,
                f"found {wb.sheetnames}, expected {expected_sheets}")
    sheets = {}
    for ws in wb.worksheets:
        header, body = read_sheet(ws)
        sheets[ws.title] = (header, body)
        for number, _values, cells in body:
            for name, cell in cells.items():
                report.item("no cell holds a formula", cell.data_type != "f", f"{ws.title}!{cell.coordinate}")
        for cell in (ws[1] if ws.max_row else ()):
            report.item("no cell holds a formula", cell.data_type != "f", f"{ws.title}!{cell.coordinate}")
    for sheet in expected_sheets:
        if sheet not in sheets:
            continue
        header = sheets[sheet][0]
        fixed = [c["name"] for c in base[sheet]]
        if sheet == "events":
            ok = header[:len(fixed)] == fixed and all(isinstance(h, str) and h for h in header) \
                and len(header) == len(set(header))
        else:
            ok = header == fixed
        report.item("columns and their order", ok, f"{sheet}: found {header}, expected {fixed}"
                    + (" followed by the sport's columns" if sheet == "events" else ""))

    def rows(sheet):
        return sheets.get(sheet, ([], []))[1]

    about = {v.get("property"): v.get("value") for _n, v, _c in rows("about")}
    properties = enumeration(next(c["values"] for c in base["about"] if c["name"] == "property"))
    report.item("about lists its properties", [v.get("property") for _n, v, _c in rows("about")] == properties,
                f"found {[v.get('property') for _n, v, _c in rows('about')]}")
    report.item("about.file_format", about.get("file_format") == schema["file_format"],
                f"found {about.get('file_format')!r}")
    version = str(about.get("schema_version") or "")
    report.item("about.schema_version", version.split(".")[0] == schema["schema_version"].split(".")[0],
                f"found {version!r}, published {schema['schema_version']}")
    report.item("about.sessions and about.events count the rows",
                about.get("sessions") == str(len(rows("bouts"))) and about.get("events") == str(len(rows("events"))),
                f"sessions {about.get('sessions')!r} for {len(rows('bouts'))} rows, events {about.get('events')!r} "
                f"for {len(rows('events'))} rows")

    declared = {}
    for number, v, _c in rows("dictionary"):
        pair = (v.get("sheet"), v.get("column"))
        report.item("dictionary declares each column once", pair not in declared, f"{pair} repeated")
        declared[pair] = v
    present = {(sheet, name) for sheet, (header, _b) in sheets.items() if sheet in base for name in header}
    report.item("dictionary covers exactly the columns", set(declared) == present,
                f"undeclared {sorted(present - set(declared), key=str)[:SHOWN]}, "
                f"without column {sorted(set(declared) - present, key=str)[:SHOWN]}")
    for sheet, columns in base.items():
        for c in columns:
            d = declared.get((sheet, c["name"]))
            if d is None:
                continue
            same = (d.get("type"), d.get("unit") or "", d.get("origin")) == (c["type"], c["unit"], c["origin"])
            report.item("dictionary type, unit and origin follow the schema", same,
                        f"{sheet}.{c['name']}: {d.get('type')}, {d.get('unit')!r}, {d.get('origin')}")
            if not c.get("sport_dependent"):
                report.item("dictionary values follow the schema",
                            (d.get("values") or "") in (c["values"], ""),
                            f"{sheet}.{c['name']}: {d.get('values')!r}")
    for (sheet, name), d in declared.items():
        report.item("dictionary types and origins are known",
                    d.get("type") in schema["types"] and d.get("origin") in schema["origins"],
                    f"{sheet}.{name}: {d.get('type')}, {d.get('origin')}")

    sport = about.get("sport") or ""
    rule = schema["protocol_columns"]
    fixed_events = [c["name"] for c in base["events"]]
    extras = sheets.get("events", ([], []))[0][len(fixed_events):]
    expected_first = [c["name"] for c in schema["sports"].get(sport, {}).get("protocol_columns", [])]
    report.item("the sport's own columns follow recorded_at", extras[:len(expected_first)] == expected_first,
                f"sport {sport!r}: found {extras}, expected first {expected_first}")
    for name in extras:
        d = declared.get(("events", name)) or {}
        source = d.get("source") or ""
        named = bool(source) and (name == column_name(source)
                                  or re.fullmatch(re.escape(column_name(source)) + r"_\d+", name) is not None)
        report.item("each sport column has its field key and the declared form",
                    named and (d.get("type"), d.get("unit") or "", d.get("origin")) == (rule["type"], rule["unit"],
                                                                                         rule["origin"]),
                    f"events.{name}: source {source!r}, {d.get('type')}, {d.get('origin')}")
        if sport == "custom":
            report.item("a Studio protocol has only question columns", source.startswith("q:"),
                        f"events.{name}: source {source!r}")

    for sheet, (header, body) in sheets.items():
        if sheet not in base:
            continue
        for number, values, _c in body:
            for name in header:
                kind = (declared.get((sheet, name)) or {}).get("type")
                report.item("each cell has the type of its column", type_ok(values.get(name), kind),
                            f"{sheet}!row {number} {name}: {values.get(name)!r} is not {kind}")

    codes = defaultdict(set)
    for number, v, _c in rows("codebook"):
        pair = (v.get("field"), v.get("code"))
        report.item("codebook lists each code once", pair not in {(f, c) for f, cs in codes.items() for c in cs},
                    f"{pair} repeated")
        codes[v.get("field")].add(v.get("code"))
        for name in ("field", "code", "label"):
            report.item("no missing-value mark in the codebook", v.get(name) not in MISSING_MARKS,
                        f"codebook!row {number} {name}: {v.get(name)!r}")

    open_columns = {(s["name"], c["name"]) for s in schema["sheets"] for c in s["columns"] if c.get("codebook_open")}
    for (sheet, name), d in declared.items():
        if sheet not in sheets or sheet in ("dictionary", "codebook"):
            continue
        values = d.get("values") or ""
        coded = values.startswith("codebook: ")
        items = enumeration(values)
        for number, row, _c in rows(sheet):
            value = row.get(name)
            if value is None:
                continue
            if coded:
                if isinstance(value, str):
                    report.item("no missing-value mark in a coded column", value not in MISSING_MARKS,
                                f"{sheet}!row {number} {name}: {value!r}")
                inside = str(value) in codes.get(values[10:], set())
                if (sheet, name) in open_columns:
                    if not inside:
                        report.warnings.append(f"{sheet}!row {number} {name}: {value!r} is not among the options "
                                               f"of codebook field {values[10:]} (open list)")
                    continue
                report.item("every coded value is in the codebook", inside,
                            f"{sheet}!row {number} {name}: {value!r} not in codebook field {values[10:]}")
            elif items is not None and sheet != "about":
                report.item("every value of a column with fixed values is one of them", allowed(value, items),
                            f"{sheet}!row {number} {name}: {value!r} not in {items}")
            elif isinstance(value, str) and value in MISSING_MARKS:
                report.warnings.append(f"{sheet}!row {number} {name}: free text {value!r} is read as missing by "
                                       f"default in pandas")

    bouts = {}
    for number, v, _c in rows("bouts"):
        key = v.get("session_key")
        report.item("session_key is unique and not empty in bouts", bool(key) and key not in bouts,
                    f"bouts!row {number}: {key!r}")
        bouts[key] = v
    for sheet in (s["name"] for s in schema["sheets"]):
        if sheet == "bouts" or not base[sheet] or base[sheet][0]["name"] != "session_key":
            continue
        for number, v, _c in rows(sheet):
            report.item("every session_key of a row exists in bouts", v.get("session_key") in bouts,
                        f"{sheet}!row {number}: {v.get('session_key')!r}")

    last = {}
    seen = defaultdict(set)
    counts = Counter()
    for number, v, _c in rows("events"):
        key, event = v.get("session_key"), v.get("event_id")
        counts[key] += 1
        ok = isinstance(event, int) and event not in seen[key] and event > last.get(key, 0)
        report.item("event_id is unique and increasing in each session", ok, f"events!row {number}: {key} {event!r}")
        seen[key].add(event)
        if isinstance(event, int):
            last[key] = max(last.get(key, 0), event)
    for key, v in bouts.items():
        report.item("bouts.n_events counts the rows of events", v.get("n_events") == counts.get(key, 0),
                    f"{key}: n_events {v.get('n_events')!r}, rows {counts.get(key, 0)}")

    for sheet, (first, second) in FRAMES.items():
        for number, v, _c in rows(sheet):
            a, b = v.get(first), v.get(second)
            if isinstance(a, int) and isinstance(b, int):
                report.item("end_frame is not before start_frame", b >= a, f"{sheet}!row {number}: {a}-{b}")

    for sheet, pairs in TIMES.items():
        for frame_name, time_name in pairs:
            text = (declared.get((sheet, time_name)) or {}).get("description") or ""
            match = re.search(r"rounded to (\d+(?:\.\d+)?) s", text)
            step = float(match.group(1)) if match else 0.01
            for number, v, _c in rows(sheet):
                frame, seconds = v.get(frame_name), v.get(time_name)
                fps = (bouts.get(v.get("session_key")) or {}).get("fps")
                if not isinstance(frame, int) or not isinstance(fps, (int, float)) or not fps:
                    report.item(f"{time_name} is {frame_name} / fps at the declared rounding",
                                seconds is None or frame is None and seconds is None,
                                f"{sheet}!row {number}: {frame!r}, {seconds!r}")
                    continue
                ok = isinstance(seconds, (int, float)) and abs(seconds - frame / fps) <= step / 2 + 1e-9
                report.item(f"{time_name} is {frame_name} / fps at the declared rounding", ok,
                            f"{sheet}!row {number}: {frame} / {fps} = {frame / fps:.6f}, written {seconds!r}")

    for sheet, (header, body) in sheets.items():
        if "athlete_side" not in header or "athlete" not in header or sheet == "bouts":
            continue
        for number, v, _c in body:
            side, label = v.get("athlete_side"), v.get("athlete")
            bout = bouts.get(v.get("session_key")) or {}
            expected = {"A": bout.get("athlete_a_label"), "B": bout.get("athlete_b_label")}.get(side)
            ok = (side is None and label is None) or (side in ("A", "B") and label == expected)
            report.item("athlete_side and athlete agree with bouts", ok,
                        f"{sheet}!row {number}: {side!r}, {label!r}, bouts gives {expected!r}")

    lines = sorted(rows("protocol"), key=lambda r: r[1].get("line_n") or 0)
    if sport == "custom":
        try:
            protocol = json.loads("\n".join(v.get("json_line") or "" for _n, v, _c in lines))
            ok = isinstance(protocol, dict) and protocol.get("fingerprint") == about.get("protocol_hash")
        except ValueError:
            ok = False
        report.item("a Studio workbook carries its protocol with the declared hash", ok, "protocol sheet")
    else:
        report.item("a built-in sport has no protocol", not lines and not about.get("protocol_hash"),
                    f"{len(lines)} protocol lines, hash {about.get('protocol_hash')!r}")
    wb.close()
    return report


def workbooks(arguments: list[str]) -> list[Path]:
    found = []
    for argument in arguments:
        path = Path(argument)
        if path.is_dir():
            found.extend(sorted(p for p in path.rglob("*.xlsx") if not p.name.startswith("~$")))
        else:
            found.append(path)
    return found


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    output = None
    if "--json" in argv:
        at = argv.index("--json")
        output = Path(argv[at + 1])
        del argv[at:at + 2]
    paths = workbooks(argv)
    if not paths:
        print("usage: python check_workbook.py WORKBOOK.xlsx|FOLDER [...] [--json RESULT.json]")
        return 2
    schema = schema_of()
    reports = [check(path, schema) for path in paths]
    total = passed = 0
    for report in reports:
        done = len(report.checks)
        ok = done - report.failed()
        examined = sum(n for n, _f in report.checks.values())
        total += done
        passed += ok
        print(f"{report.path}: {ok} of {done} checks passed ({examined} items examined)"
              + (f"; {len(report.warnings)} warnings" if report.warnings else ""))
        for name, (_n, failures) in report.checks.items():
            if failures:
                print(f"   FAILED {name}: {len(failures)}")
                for failure in failures[:SHOWN]:
                    print(f"      {failure}")
        for warning in report.warnings[:SHOWN]:
            print(f"   warning: {warning}")
    print(f"total: {len(reports)} workbooks; {passed} of {total} checks passed")
    if output is not None:
        output.write_text(json.dumps({"workbooks": [r.as_dict() for r in reports], "checks": total,
                                      "passed": passed}, indent=1), encoding="utf-8")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
