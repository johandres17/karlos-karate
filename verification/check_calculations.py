from __future__ import annotations

import csv
import io
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
FPS = 30000 / 1001
POINTS = {"YUKO": 1, "WAZA": 2, "WAZA-ARI": 2, "IPPON": 3}
STATES = ("fighting", "non_fighting", "stoppage", "unobservable")
LABEL = {"fighting": "fighting", "non_fighting": "preparatory", "stoppage": "stoppage",
         "unobservable": "unobservable"}
COLUMNS = ["t_s", "active_s", "phase", "pts_aka", "pts_ao", "lead", "pen_aka", "pen_ao"]


def merge(intervals):
    out = []
    for a, b in sorted(intervals):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def is_penalty(row):
    text = f"{row['category']} {row['technique']}".lower()
    return bool((row.get("sport_specific_data") or {}).get("sanction")) or row["category"] == "PENALTY" \
        or any(word in text for word in ("chui", "hansoku", "shikkaku"))


def combined_columns(session):
    rows = sorted(session["annotations"], key=lambda a: (a["f_start"], a["f_end"]))
    start = session["fight_start"]
    stops = {ath: merge([(a["f_start"], a["f_end"]) for a in rows
                         if a["category"] == "REFEREE STOP" and a["athlete"] == ath]) for ath in ("AKA", "AO")}
    points = {"AKA": 0, "AO": 0}
    penalties = {"AKA": 0, "AO": 0}
    out = []
    for a in rows:
        until = max(start, a["f_start"])
        stopped = sum(max(0, min(f, until) - max(i, start)) for i, f in stops.get(a["athlete"], []))
        active = max(0.0, (until - start - stopped) / FPS)
        phase = f"Minute_{int(active // 60) + 1}" if active <= 180 else "Atoshibaraku"
        sign = 1 if a["athlete"] == "AKA" else -1 if a["athlete"] == "AO" else 0
        out.append({"t_s": round(a["f_start"] / FPS, 2), "active_s": round(active, 2), "phase": phase,
                    "pts_aka": points["AKA"], "pts_ao": points["AO"],
                    "lead": (points["AKA"] - points["AO"]) * sign,
                    "pen_aka": penalties["AKA"], "pen_ao": penalties["AO"],
                    "f_start": a["f_start"], "f_end": a["f_end"]})
        value = POINTS.get((a.get("score") or "").upper(), 0)
        if value and a["athlete"] in points:
            points[a["athlete"]] += value
        if is_penalty(a) and a["athlete"] in penalties:
            penalties[a["athlete"]] += 1
    return out


def csv_rows(path: Path):
    text = path.read_text(encoding="utf-8-sig")
    return list(csv.DictReader(io.StringIO("\n".join(l for l in text.splitlines() if not l.startswith("#")))))


def check_combined(data: Path) -> dict:
    session = json.loads((data / "illustrative_bout_combined.karlos").read_text(encoding="utf-8"))
    program = csv_rows(data / "illustrative_bout_combined.csv")
    independent = combined_columns(session)
    agree = {c: 0 for c in COLUMNS}
    differences = []
    for p, q in zip(program, independent):
        assert int(p["f_start"]) == q["f_start"] and int(p["f_end"]) == q["f_end"]
        for c in COLUMNS:
            same = abs(float(p[c]) - float(q[c])) < 0.006 if c in ("t_s", "active_s") else str(p[c]) == str(q[c])
            agree[c] += same
            if not same:
                differences.append((c, q["f_start"], p[c], q[c]))
    return {"checks": len(program) * len(COLUMNS), "reproduced": sum(agree.values()), "differences": differences[:20]}


def sheet_rows(ws):
    return [tuple("" if v is None else v for v in row) for row in ws.iter_rows(values_only=True)]


def check_time_motion(data: Path) -> dict:
    session = json.loads((data / "illustrative_bout_time_motion.karlos").read_text(encoding="utf-8"))
    start, end = session["fight_start"], session["fight_end"]

    def intervals(athlete):
        out = []
        marks = sorted((a for a in session["annotations"] if a["athlete"] == athlete), key=lambda a: a["f_start"])
        for a in marks:
            first, last = max(a["f_start"], start), min(a["f_end"], end)
            if last >= first:
                out.append((a["technique"], first, last))
        if out:
            state, first, _ = out[-1]
            out[-1] = (state, first, end)
        return out

    expected = {}
    for ath in ("AKA", "AO"):
        marks = intervals(ath)
        seconds = {s: sum((b - a + 1) / FPS for state, a, b in marks if state == s) for s in STATES}
        total = (end - start + 1) / FPS
        fighting = [(b - a + 1) / FPS for state, a, b in marks if state == "fighting"]
        expected[ath] = {"total": round(total, 2), "s": {s: round(v, 2) for s, v in seconds.items()},
                         "pct": {s: round(100 * v / total, 1) for s, v in seconds.items()},
                         "periods": len(fighting), "mean": round(statistics.mean(fighting), 2) if fighting else None,
                         "intervals": [(LABEL[state], a, b) for state, a, b in marks]}

    rows = sheet_rows(load_workbook(data / "illustrative_bout_time_motion.xlsx")["Time-Motion"])
    header = next(r for r in rows if r[:3] == ("Athlete", "Round", "Source"))
    col = {name: i for i, name in enumerate(header)}
    summary = {r[0]: r for r in rows if len(r) > 3 and r[0] in ("AKA", "AO") and r[1] == 1 and r[2] == "marked"}
    listed = defaultdict(list)
    for r in rows:
        if len(r) > 8 and r[0] in ("AKA", "AO") and isinstance(r[2], int) and r[3] in LABEL.values():
            listed[r[0]].append((r[3], int(r[7]), int(r[8])))
    result = {"checks": 0, "reproduced": 0, "differences": []}

    def compare(name, program, independent, tolerance=0.006):
        same = abs(float(program) - float(independent)) <= tolerance
        result["checks"] += 1
        result["reproduced"] += same
        if not same:
            result["differences"].append((name, program, independent))

    for ath in ("AKA", "AO"):
        r = summary[ath]
        compare(f"{ath} total", r[col["Round s"]], expected[ath]["total"])
        for s in STATES:
            compare(f"{ath} {s} s", r[col[f"{LABEL[s]} s"]], expected[ath]["s"][s])
            compare(f"{ath} {s} %", r[col[f"{LABEL[s]} %"]], expected[ath]["pct"][s])
        compare(f"{ath} periods", r[col["Fighting periods"]], expected[ath]["periods"], 0)
        compare(f"{ath} mean", r[col["Mean fighting period s"]], expected[ath]["mean"])
        same = sum(1 for x, y in zip(listed[ath], expected[ath]["intervals"]) if x == y)
        result["checks"] += len(expected[ath]["intervals"])
        result["reproduced"] += same
    return result


def check_technical_tactical(data: Path) -> dict:
    session = json.loads((data / "illustrative_bout_technical_tactical.karlos").read_text(encoding="utf-8"))
    rows = session["annotations"]
    expected = {"category": {}, "technique": {}, "actions": {}}
    for ath in ("AKA", "AO"):
        mine = [r for r in rows if r["athlete"] == ath]
        expected["actions"][ath] = len(mine)
        expected["category"][ath] = Counter(r["category"] for r in mine)
        expected["technique"][ath] = Counter(r["technique"] for r in mine)
    sheet = sheet_rows(load_workbook(data / "illustrative_bout_technical_tactical.xlsx")["Technical-Tactical"])
    result = {"checks": 0, "reproduced": 0, "differences": []}
    block = None
    for r in sheet:
        if r and r[0] in ("Overview", "Category", "Technique", "Limb", "Outcome", "Tactical context",
                          "Actions per round"):
            block = r[0]
            continue
        if not r or r[0] == "" or block is None or len(r) < 3:
            continue
        for j, ath in ((1, "AKA"), (2, "AO")):
            if block == "Category":
                value = expected["category"][ath].get(r[0], 0)
            elif block == "Technique":
                value = expected["technique"][ath].get(r[0], 0)
            elif block == "Overview" and r[0] == "Actions":
                value = expected["actions"][ath]
            else:
                continue
            same = int(r[j] or 0) == value
            result["checks"] += 1
            result["reproduced"] += same
            if not same:
                result["differences"].append((block, r[0], ath, r[j], value))
    return result


def main():
    data = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "examples" / "illustrative_bout"
    results = {"combined": check_combined(data), "time_motion": check_time_motion(data),
               "technical_tactical": check_technical_tactical(data)}
    for name, r in results.items():
        print(f"{name}: {r['reproduced']}/{r['checks']} values reproduced")
        for d in r["differences"]:
            print("   ", d)
    total = sum(r["checks"] for r in results.values())
    ok = sum(r["reproduced"] for r in results.values())
    print(f"total: {ok}/{total} values reproduced")
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps({"records": results, "values": total, "reproduced": ok}, indent=1),
                                     encoding="utf-8")
    sys.exit(0 if ok == total else 1)


if __name__ == "__main__":
    main()
