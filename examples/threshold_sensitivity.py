from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
SESSION = ROOT / "examples" / "illustrative_bout" / "illustrative_bout_combined.karlos"
THRESHOLDS = (1.0, 2.0, 3.0)


def exporter():
    spec = importlib.util.spec_from_file_location("export_example_workbooks",
                                                  ROOT / "scripts" / "export_example_workbooks.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def derived(path: Path) -> dict:
    book = openpyxl.load_workbook(path, read_only=True)
    out: dict = {}
    for row in book["tm_rounds"].iter_rows(min_row=2, values_only=True):
        if row[3] == "bout" and row[5] == "derived":
            out[row[2]] = {"interval_s": row[6], "fighting_periods": row[7], "mean_fighting_period_s": row[8]}
    for row in book["tm_states"].iter_rows(min_row=2, values_only=True):
        if row[3] == "bout" and row[5] == "derived" and row[6] == "fighting":
            out[row[2]].update(fighting_s=row[8], fighting_pct=row[9])
    return out


def main() -> None:
    session = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else SESSION
    result_path = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None
    module = exporter()
    module.isolate()
    module.start()
    stored = json.loads(session.read_text(encoding="utf-8"))
    pack = type(module.activate(stored))
    original = pack.tiempo_movimiento
    folder = Path(tempfile.mkdtemp(prefix="karlos_theta_"))
    result = {"session": session.name, "fps": module.FPS, "thresholds": {}}
    for theta in THRESHOLDS:
        pack.tiempo_movimiento = lambda self, theta=theta: {**(original(self) or {}), "gap_s": theta}
        target = folder / f"theta_{theta:g}.xlsx"
        if not module.export(session, target, module.FPS):
            sys.exit(f"{target.name} was not written")
        result["thresholds"][f"{theta:g}"] = derived(target)
    pack.tiempo_movimiento = original
    for theta, athletes in result["thresholds"].items():
        for athlete, values in athletes.items():
            print(f"theta {theta} s  {athlete}: {values['fighting_periods']} periods, mean "
                  f"{values['mean_fighting_period_s']} s, fighting {values['fighting_s']} s "
                  f"({values['fighting_pct']}% of {values['interval_s']} s)")
    if result_path is not None:
        result_path.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
