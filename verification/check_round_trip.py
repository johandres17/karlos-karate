from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from karlos_ediciones import karate

karate.poner_en_marcha()

from karlos_core import catalogo
from karlos_core.controllers.session_manager import SessionManager

catalogo.establecer("karate")

FPS = 30000 / 1001
MODES = {"combined": "complete", "time_motion": "time_motion", "technical_tactical": "technical_tactical"}
FIELDS = ["athlete", "category", "subcategory", "technique", "level", "score", "f_start", "f_end", "notes"]
EXTRA = ["stance", "action_type", "contact", "sanction", "reason"]


def level_only(value: str) -> str:
    if " | " not in value:
        return value
    parts = dict(part.split(": ", 1) for part in value.split(" | ") if ": " in part)
    return parts.get("Level", "")


def check(data: Path, name: str, analysis: str) -> dict:
    csv_format = catalogo.activo().salidas().csv_del_combate()
    session = json.loads((data / f"illustrative_bout_{name}.karlos").read_text(encoding="utf-8"))
    rows = [SessionManager.annotation_from_dict(a) for a in session["annotations"]]
    bout = dict(session.get("bout_info") or {})
    if analysis != "complete":
        bout["analysis"] = analysis
    text = csv_format.componer(rows, bout_info=bout, video=session["video_path"], fps=FPS,
                               fight_start=session["fight_start"], fight_end=session["fight_end"],
                               evaluador="default", ocasion=1)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "bout.csv"
        path.write_text(text, encoding="utf-8")
        _, read_back = csv_format.leer(path)
    stored = (data / f"illustrative_bout_{name}.csv").read_text(encoding="utf-8-sig")
    before = sorted(rows, key=lambda a: (a.f_start, a.f_end))
    after = sorted(read_back, key=lambda a: (a.f_start, a.f_end))
    assert len(before) == len(after), (name, len(before), len(after))
    preserved, mismatches = 0, []
    for o, r in zip(before, after):
        for field in FIELDS:
            a = getattr(o, field) or ""
            b = getattr(r, field) or ""
            if field == "notes":
                a = str(a).replace("\n", " ")
            if field == "level":
                a = level_only(str(a))
            if str(a) == str(b):
                preserved += 1
            else:
                mismatches.append((field, o.f_start, str(a), str(b)))
        for key in EXTRA:
            a = (o.sport_specific_data or {}).get(key, "") or ""
            b = (r.sport_specific_data or {}).get(key, "") or ""
            if str(a) == str(b):
                preserved += 1
            else:
                mismatches.append((key, o.f_start, str(a), str(b)))
    result = {"rows": len(before), "fields": len(before) * (len(FIELDS) + len(EXTRA)), "preserved": preserved,
              "mismatches": mismatches[:20], "matches_stored_csv": text == stored}
    if analysis == "technical_tactical":
        result["absent_durations"] = [sum(1 for o in before if o.duration_s is None),
                                      sum(1 for r in after if r.duration_s is None)]
    return result


def main():
    data = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "examples" / "illustrative_bout"
    results = {name: check(data, name, analysis) for name, analysis in MODES.items()}
    total = sum(r["fields"] for r in results.values())
    kept = sum(r["preserved"] for r in results.values())
    for name, r in results.items():
        print(f"{name}: {r['preserved']}/{r['fields']} fields preserved in {r['rows']} rows; "
              f"same as the stored CSV: {r['matches_stored_csv']}")
    print(f"total: {kept}/{total} fields preserved")
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps({"records": results, "fields": total, "preserved": kept}, indent=1),
                                     encoding="utf-8")
    sys.exit(0 if kept == total else 1)


if __name__ == "__main__":
    main()
