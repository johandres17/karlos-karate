from __future__ import annotations

import importlib
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("KARLOS_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT / "verification"))
FPS = 25
FRAMES = 5200
BOUT = (100, 5100)
TSUKI_SCORE = ("ataque", "Tsuki|Rear", "|Chudan", "Act:Direct", "Res:Score")
TSUKI_MISS = ("ataque", "Tsuki|Rear", "|Chudan", "Act:Direct", "Res:NoScore")
JODAN_KICK = ("ataque", "Mawashi Geri|Lead", "|Jodan", "Act:Direct", "Res:Score")
CHUDAN_KICK = ("ataque", "Mawashi Geri|Lead", "|Chudan", "Act:Direct", "Res:Score")
DODGE = ("Dodge",)
STOP = ("parada", "Referee")
PLAN = {
    "AKA": [("A1", 350, 362, TSUKI_SCORE), ("A2", 400, 650, STOP), ("A3", 700, 715, JODAN_KICK),
            ("A4", 900, 1000, STOP), ("A5", 1924, 1930, DODGE), ("A6", 1950, 1960, DODGE),
            ("A7", 4950, 4956, TSUKI_MISS), ("A8", 4975, 4980, TSUKI_MISS)],
    "AO": [("B1", 300, 312, TSUKI_SCORE), ("B8", 450, 600, STOP), ("B7", 830, 860, DODGE),
           ("B2", 850, 1050, STOP), ("B3", 2000, 2015, CHUDAN_KICK), ("B4", 3000, 3010, TSUKI_MISS),
           ("B5", 3061, 3070, TSUKI_MISS), ("B6", 3122, 3130, TSUKI_MISS)],
}
EVENTS = {
    "B1": {"start_s": 12.0, "active_time_s": 8.0, "period": "Minute_1", "points": 1, "points_a": 0, "points_b": 0, "lead": 0},
    "A1": {"start_s": 14.0, "active_time_s": 10.0, "period": "Minute_1", "points": 1, "points_a": 0, "points_b": 1, "lead": -1},
    "A2": {"start_s": 16.0, "active_time_s": 12.0, "period": "Minute_1", "points": 0, "points_a": 1, "points_b": 1, "lead": 0},
    "B8": {"start_s": 18.0, "active_time_s": 14.0, "period": "Minute_1", "points": 0, "points_a": 1, "points_b": 1, "lead": 0},
    "A3": {"start_s": 28.0, "active_time_s": 14.0, "period": "Minute_1", "points": 3, "points_a": 1, "points_b": 1, "lead": 0},
    "B7": {"start_s": 33.2, "active_time_s": 23.2, "period": "Minute_1", "points": 0, "points_a": 4, "points_b": 1, "lead": -3},
    "B2": {"start_s": 34.0, "active_time_s": 24.0, "period": "Minute_1", "points": 0, "points_a": 4, "points_b": 1, "lead": -3},
    "A4": {"start_s": 36.0, "active_time_s": 22.0, "period": "Minute_1", "points": 0, "points_a": 4, "points_b": 1, "lead": 3},
    "A5": {"start_s": 76.96, "active_time_s": 58.96, "period": "Minute_1", "points": 0, "points_a": 4, "points_b": 1, "lead": 3},
    "A6": {"start_s": 78.0, "active_time_s": 60.0, "period": "Minute_2", "points": 0, "points_a": 4, "points_b": 1, "lead": 3},
    "B3": {"start_s": 80.0, "active_time_s": 62.0, "period": "Minute_2", "points": 2, "points_a": 4, "points_b": 1, "lead": -3},
    "B4": {"start_s": 120.0, "active_time_s": 102.0, "period": "Minute_2", "points": 0, "points_a": 4, "points_b": 3, "lead": -1},
    "B5": {"start_s": 122.44, "active_time_s": 104.44, "period": "Minute_2", "points": 0, "points_a": 4, "points_b": 3, "lead": -1},
    "B6": {"start_s": 124.88, "active_time_s": 106.88, "period": "Minute_2", "points": 0, "points_a": 4, "points_b": 3, "lead": -1},
    "A7": {"start_s": 198.0, "active_time_s": 180.0, "period": "Minute_4", "points": 0, "points_a": 4, "points_b": 3, "lead": 1},
    "A8": {"start_s": 199.0, "active_time_s": 181.0, "period": "Atoshibaraku", "points": 0, "points_a": 4, "points_b": 3, "lead": 1},
}
BOUT_VALUES = {"fight_duration_s": 200.0, "stopped_time_s": 18.0, "active_time_s": 182.0}
TM_ROUNDS = {
    "AKA": {"round_s": 200.04, "fighting_periods": 4, "mean_fighting_period_s": 0.97},
    "AO": {"round_s": 200.04, "fighting_periods": 5, "mean_fighting_period_s": 1.03},
}
TM_STATES = {
    "AKA": {"fighting": 3.88, "stoppage": 18.08, "non_fighting": 178.08},
    "AO": {"fighting": 5.16, "stoppage": 18.08, "non_fighting": 176.8},
}
TOLERANCE = 0.0051


def build(work: Path) -> Path:
    import make_scripted_records as m

    m.isolate()
    sys.path.insert(0, str(ROOT / "src"))
    importlib.import_module("karlos_ediciones.karlos").poner_en_marcha()
    from PySide6.QtWidgets import QApplication, QMessageBox

    from karlos_core import catalogo
    from karlos_core.utils.i18n import I18n
    from karlos_core.views.bout_info_popup import BoutInfoPopup
    from karlos_core.views.fight_end_popup import FightEndPopup

    app = QApplication.instance() or QApplication([])
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
    QMessageBox.information = staticmethod(lambda *a, **k: None)
    QMessageBox.warning = staticmethod(lambda *a, **k: m.MESSAGES.append(" | ".join(str(x) for x in a[1:])))
    FightEndPopup.exec = lambda self: 0
    BoutInfoPopup.exec = lambda self: 0
    I18n().set_lang("en")
    catalogo.establecer("karate")
    source = work / "known_answers.mp4"
    sys.argv = ["make_sample_video.py", str(source), str(FRAMES), str(FPS)]
    sys.path.insert(0, str(ROOT / "examples"))
    importlib.import_module("make_sample_video").main()
    folder = work / "combined"
    folder.mkdir()
    video = folder / source.name
    os.symlink(source, video)
    driver = m.Driver("karate", "complete", video, 1)
    order = {}
    for code in ("AKA", "AO"):
        driver.athlete(code)
        driver.mark(BOUT[0], "F")
        for name, onset, offset, path in PLAN[code]:
            before = len(driver.rows)
            driver.ctl.video_manager.goto(onset)
            driver.ctl._marcar_inicio()
            for key in path:
                driver.ctl._guia_elegir(key)
            if driver.ctl.state_machine.can_select_technique() is False or \
                    getattr(driver.ctl, "_arbol_listo", None) is not None:
                driver.ctl.video_manager.goto(offset)
                driver.ctl._marcar_fin()
            app.processEvents()
            if not driver.ctl.state_machine.can_mark_start():
                driver.ctl.state_machine.reset()
            if len(driver.rows) != before + 1:
                sys.exit(f"{name}: {len(driver.rows) - before} rows were created; {m.MESSAGES[-3:]}")
            order[name] = (onset, offset)
        driver.mark(BOUT[1], "G")
        if code == "AKA":
            driver.ctl.fight_controller.on_analyze_other_athlete()
            app.processEvents()
    driver.export(work, "known_answers")
    driver.close()
    return work / "scripted_bout_known_answers.xlsx"


def sheets(path: Path) -> dict[str, list[dict]]:
    import openpyxl

    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = {}
    for sheet in book.worksheets:
        rows = list(sheet.iter_rows(values_only=True))
        out[sheet.title] = [dict(zip(rows[0], row)) for row in rows[1:]] if rows else []
    return out


def compare(book: dict) -> dict:
    results = []

    def check(where, column, written, expected):
        if isinstance(expected, float):
            ok = isinstance(written, (int, float)) and abs(written - expected) <= TOLERANCE
        else:
            ok = written == expected
        results.append({"where": where, "column": column, "written": written, "expected": expected, "ok": ok})

    side = {"AKA": "A", "AO": "B"}
    found = {}
    for row in book["events"]:
        found.setdefault((row["athlete_side"], row["start_frame"], row["end_frame"]), []).append(row)
    check("events", "rows", len(book["events"]), sum(len(entries) for entries in PLAN.values()))
    for code, entries in PLAN.items():
        for name, onset, offset, _path in entries:
            rows = found.get((side[code], onset, offset), [])
            if len(rows) != 1:
                results.append({"where": name, "column": "row", "written": len(rows), "expected": [side[code], onset, offset], "ok": False})
                continue
            row = rows[0]
            for column, expected in EVENTS[name].items():
                check(name, column, row[column], expected)
    bout = book["bouts"][0]
    for column, expected in BOUT_VALUES.items():
        check("bout", column, bout[column], expected)
    for code, values in TM_ROUNDS.items():
        rows = [r for r in book["tm_rounds"] if r["athlete"] == code and r["source"] == "derived" and r["scope"] == "round"]
        if len(rows) != 1:
            results.append({"where": f"tm_rounds {code}", "column": "rows", "written": len(rows), "expected": 1, "ok": False})
            continue
        for column, expected in values.items():
            check(f"tm_rounds {code}", column, rows[0][column], expected)
    for code, states in TM_STATES.items():
        rows = {r["state_key"]: r for r in book["tm_states"]
                if r["athlete"] == code and r["source"] == "derived" and r["scope"] == "round"}
        for key, expected in states.items():
            check(f"tm_states {code}", key, rows.get(key, {}).get("time_s"), expected)
    return {"compared": len(results), "matched": sum(r["ok"] for r in results), "results": results}


def main() -> None:
    work = Path(tempfile.mkdtemp(prefix="karlos_known_"))
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "verification" / "results" / "known_answers.json"
    workbook = build(work)
    report = compare(sheets(workbook))
    report["fps"] = FPS
    report["bout"] = list(BOUT)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    for r in report["results"]:
        if not r["ok"]:
            print("MISMATCH", r["where"], r["column"], "written", r["written"], "expected", r["expected"])
    print(f"known answers: {report['matched']} of {report['compared']} values matched")
    sys.exit(0 if report["matched"] == report["compared"] else 1)


if __name__ == "__main__":
    main()
