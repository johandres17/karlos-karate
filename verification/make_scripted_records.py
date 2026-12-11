from __future__ import annotations

import importlib
import json
import os
import random
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPORTS = {"taekwondo": "taekwondo", "boxing": "box", "kickboxing": "kickboxing", "custom": "custom"}
EXAMPLE_PROTOCOL = ROOT / "examples" / "protocols" / "example_protocol.json"
RECORDS = {"complete": "combined", "time_motion": "time_motion", "technical_tactical": "technical_tactical"}
GAM_JEOM_RECORD = "gam_jeom"
LEAD, ROUND, REST, TAIL = 300, 3000, 300, 200
SLOTS, STRIDE = 14, 200
STOP_SLOT, SHARED_STOP_SLOT, SANCTION_SLOT, UNKNOWN_SLOT = 5, 8, 10, 12
PLAIN_STOP = {"taekwondo": "Kal-yeo", "box": "Break", "kickboxing": "Break"}
SANCTION_STOP = {"taekwondo": "Gam-jeom", "box": "Warning", "kickboxing": "Official Warning"}
LAST_TEN_STOP = {"taekwondo": "Gam-jeom (passivity, last 10 s)"}
GAM_JEOM_PLAN = {"AKA": ("action", "sanction", "action", "sanction_last", "action"),
                 "AO": ("action", "sanction_last", "action", "sanction")}
STOP_KINDS = ("stop", "sanction", "sanction_last")
AVOID = {"parada", "no_ident", "Mot:Other"}
AVOID_CUSTOM = AVOID | {"descartar"}
STATES = ("non_fighting", "fighting", "stoppage")
MESSAGES: list[str] = []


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


def rounds_of(count: int) -> list[tuple[int, int]]:
    return [(LEAD + n * (ROUND + REST), LEAD + n * (ROUND + REST) + ROUND) for n in range(count)]


def write_video(path: Path, frames: int) -> None:
    sys.argv = ["make_sample_video.py", str(path), str(frames)]
    sys.path.insert(0, str(ROOT / "examples"))
    importlib.import_module("make_sample_video").main()


class Driver:
    def __init__(self, sport: str, analysis: str, video: Path, seed: int):
        from PySide6.QtWidgets import QApplication

        from karlos_core import catalogo, identidad
        from karlos_core.controllers.annotation_controller import AnnotationController
        from karlos_core.models.state import FightSession
        from karlos_core.utils.config_loader import load_config
        from karlos_core.views.dialogo_analisis import ANALISIS

        self.app = QApplication.instance() or QApplication([])
        self.sport = sport
        self.analysis = analysis
        self.rng = random.Random(seed)
        self.script: list[dict] = []
        catalogo.establecer(sport)
        self.pack = catalogo.activo()
        config, meta = load_config(sport)
        identidad.ajustes().setValue(ANALISIS, analysis)
        self.ctl = AnnotationController(config, meta)
        self.ctl.aplicar_modo_inicial()
        self.ctl.show()
        self.ctl._poner_analisis_activo(analysis)
        self.ctl.sessions = [FightSession(id=1, video_path=str(video), video_name=video.name,
                                          status="Pending", fps=30000 / 1001)]
        self.ctl._on_session_selected(0)
        self.app.processEvents()
        assert self.ctl._analisis_del_combate() == analysis
        self.rounds = rounds_of(self.pack.reglamento.asaltos)

    @property
    def rows(self) -> list:
        return self.ctl.window.table_view.records

    def athlete(self, code: str) -> None:
        self.ctl.window.annotation_panel.set_athlete(code)
        self.app.processEvents()

    def mark(self, frame: int, key: str) -> None:
        self.ctl.video_manager.goto(frame)
        (self.ctl._on_fight_start_with_ui if key == "F" else self.ctl._on_fight_end_handler)()
        self.app.processEvents()

    def answers(self, first: tuple[str, ...]) -> list[str]:
        chosen = []
        for key in first:
            self.ctl._guia_elegir(key)
            chosen.append(key)
        while getattr(self.ctl, "_arbol", None) is not None:
            step = self.ctl._arbol.paso_actual()
            if step is None:
                break
            avoid = AVOID_CUSTOM if self.sport == "custom" else AVOID
            keys = [key for _label, key in step.opciones if key not in avoid]
            key = self.rng.choice(keys)
            self.ctl._guia_elegir(key)
            chosen.append(key)
        return chosen

    def opening(self, kind: str) -> tuple[str, ...]:
        if kind == "action":
            return ()
        if kind == "unknown":
            return ("no_ident",)
        if self.sport == "custom":
            stops = self.pack.protocolo()["stops"]
            if not stops:
                return ()
            return ("parada", f"P:{stops[0] if kind == 'stop' else stops[-1]}")
        stop = {"stop": PLAIN_STOP, "sanction": SANCTION_STOP, "sanction_last": LAST_TEN_STOP}[kind][self.sport]
        if self.sport == "box":
            return ("otra", "parada", f"P:{stop}")
        return ("parada", f"P:{stop}")

    def enter(self, code: str, kind: str, onset: int, offset: int) -> None:
        before = [id(row) for row in self.rows]
        names = [row.technique for row in self.rows]
        self.ctl.video_manager.goto(onset)
        self.ctl._marcar_inicio()
        chosen = self.answers(self.opening(kind))
        events = self.analysis == "technical_tactical"
        if not events and self.ctl.state_machine.can_select_technique() is False:
            self.ctl.video_manager.goto(offset)
            self.ctl._marcar_fin()
        elif not events and getattr(self.ctl, "_arbol_listo", None) is not None:
            self.ctl.video_manager.goto(offset)
            self.ctl._marcar_fin()
        self.app.processEvents()
        machine = self.ctl.state_machine
        if not machine.can_mark_start():
            machine.reset()
        created = [i for i, row in enumerate(self.rows) if id(row) not in before]
        renamed = [i for i, row in enumerate(self.rows)
                   if id(row) in before and i < len(names) and row.technique != names[i]]
        self.script.append({"athlete": code, "kind": kind, "onset": onset,
                            "offset": onset if events else offset, "answers": chosen,
                            "rows_created": len(created), "rows_renamed": len(renamed)})

    def plan(self, code: str) -> list[tuple[int, str, int, int]]:
        shift = 0 if code == "AKA" else 3
        entries = []
        for number, (start, _end) in enumerate(self.rounds, 1):
            for slot in range(SLOTS):
                base = start + 100 + slot * STRIDE
                kind = "action"
                if slot == SHARED_STOP_SLOT and number == 1:
                    kind = "stop"
                elif slot == STOP_SLOT + (0 if code == "AKA" else 1):
                    kind = "stop"
                elif slot == SANCTION_SLOT and number == (2 if code == "AKA" else 3):
                    kind = "sanction"
                elif slot == UNKNOWN_SLOT and number == 3:
                    kind = "unknown"
                onset = base + shift + self.rng.randint(0, 50)
                length = self.rng.randint(60, 120) if kind in STOP_KINDS else self.rng.randint(6, 45)
                entries.append((number, kind, onset, onset + length))
        return entries

    def gam_jeom_plan(self, code: str) -> list[tuple[int, str, int, int]]:
        start = self.rounds[0][0]
        entries = []
        for slot, kind in enumerate(GAM_JEOM_PLAN[code]):
            onset = start + 100 + (2 * slot + (0 if code == "AKA" else 1)) * STRIDE + self.rng.randint(0, 50)
            length = self.rng.randint(60, 120) if kind in STOP_KINDS else self.rng.randint(6, 45)
            entries.append((1, kind, onset, onset + length))
        return entries

    def annotate(self, plan=None) -> None:
        plan = plan or self.plan
        for code in ("AKA", "AO"):
            self.athlete(code)
            entries = plan(code)
            for number, (start, end) in enumerate(self.rounds, 1):
                if code == "AKA":
                    self.mark(start, "F")
                for round_number, kind, onset, offset in entries:
                    if round_number != number:
                        continue
                    self.enter(code, kind, onset, offset)
                if code == "AKA":
                    self.mark(end, "G")
            if code == "AKA":
                self.ctl.fight_controller.on_analyze_other_athlete()
                self.app.processEvents()

    def phases(self) -> None:
        for code in ("AKA", "AO"):
            if code == "AO":
                self.ctl._on_analyze_other_direct()
                self.app.processEvents()
            self.athlete(code)
            shift = 0 if code == "AKA" else 4
            for start, end in self.rounds:
                first, last = start + shift, end - shift
                self.mark(first, "F")
                frame = first
                state = 0
                while frame < last - 40:
                    self.ctl.video_manager.goto(frame)
                    self.ctl._marcar_fase(STATES[state])
                    self.script.append({"athlete": code, "kind": "phase", "onset": frame,
                                        "answers": [STATES[state]]})
                    frame += self.rng.randint(25, 320)
                    state = self.rng.choice([s for s in range(len(STATES)) if s != state])
                self.mark(last, "G")
        self.app.processEvents()

    def export(self, out: Path, name: str) -> dict:
        from karlos_core.models.state import FightSession

        ctl = self.ctl
        ctl._save_session()
        manager = ctl.session_manager
        stored = manager._session_path(ctl._video_path, ctl._active_evaluator_id(), ctl._active_occasion())
        text = Path(stored).read_text(encoding="utf-8")
        text = text.replace(json.dumps(str(ctl._video_path)), json.dumps(Path(ctl._video_path).name))
        (out / f"scripted_bout_{name}.karlos").write_text(text, encoding="utf-8")
        video = ctl.video_manager
        session = FightSession(id=1, video_path=ctl._video_path, status="In Progress",
                               bout_metadata=dict(ctl._bout_info), annotations=list(self.rows), fps=video.fps)
        start, end = video.fight_start, video.fight_end
        duration = (end - start) / video.fps
        done = ctl._export_session(session, out / f"scripted_bout_{name}.xlsx",
                                   fight_start=start, fight_end=end, fight_duration=duration)
        if not done:
            sys.exit(f"{name}.xlsx was not written: {MESSAGES[-3:]}")
        content = {"sport": self.sport, "analysis": self.analysis, "rounds": self.rounds,
                   "entries": self.script}
        if self.sport == "custom":
            content["protocol_hash"] = self.pack.huella
        (out / f"scripted_bout_{name}_script.json").write_text(
            json.dumps(content, indent=1), encoding="utf-8")
        return {"rows": len(self.rows), "entries": len(self.script), "fight": [start, end]}

    def close(self) -> None:
        self.ctl.shortcuts.unregister()
        self.ctl.window.close()
        self.app.processEvents()


def main() -> None:
    protocol = EXAMPLE_PROTOCOL
    if "--protocol" in sys.argv:
        at = sys.argv.index("--protocol")
        protocol = Path(sys.argv[at + 1]).resolve()
        del sys.argv[at:at + 2]
    given = None
    if "--video" in sys.argv:
        at = sys.argv.index("--video")
        given = Path(sys.argv[at + 1]).resolve()
        del sys.argv[at:at + 2]
    if len(sys.argv) < 3 or sys.argv[1] not in SPORTS:
        sys.exit("usage: python make_scripted_records.py taekwondo|boxing|kickboxing|custom OUT_DIR [SEED] "
                 "[--protocol PROTOCOL.json] [--video VIDEO]")
    sport = SPORTS[sys.argv[1]]
    out = Path(sys.argv[2]).resolve()
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    out.mkdir(parents=True, exist_ok=True)
    isolate()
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
    QMessageBox.warning = staticmethod(lambda *a, **k: MESSAGES.append(" | ".join(str(x) for x in a[1:])))
    FightEndPopup.exec = lambda self: 0
    BoutInfoPopup.exec = lambda self: 0
    I18n().set_lang("en")
    if sport == "custom":
        from karlos_libre import protocolo as pr
        from karlos_libre.studio import STUDIO

        STUDIO.activar(pr.de_json(protocol.read_text(encoding="utf-8")))
    catalogo.establecer(sport)
    rounds = rounds_of(catalogo.activo().reglamento.asaltos)
    work = Path(tempfile.mkdtemp(prefix="karlos_scripted_"))
    source = work / "scripted_bout.mp4"
    if given is None:
        write_video(source, rounds[-1][1] + TAIL)
    else:
        shutil.copyfile(given, source)
    for analysis, name in RECORDS.items():
        folder = work / name
        folder.mkdir()
        video = folder / source.name
        os.symlink(source, video)
        driver = Driver(sport, analysis, video, seed)
        if analysis == "time_motion":
            driver.phases()
        else:
            driver.annotate()
        summary = driver.export(out, name)
        driver.close()
        print(f"{name}: {summary['rows']} rows from {summary['entries']} scripted entries; "
              f"bout {summary['fight'][0]}-{summary['fight'][1]}")
    if sport in LAST_TEN_STOP:
        folder = work / GAM_JEOM_RECORD
        folder.mkdir()
        video = folder / source.name
        os.symlink(source, video)
        driver = Driver(sport, "complete", video, seed)
        driver.rounds = driver.rounds[:1]
        driver.annotate(driver.gam_jeom_plan)
        summary = driver.export(out, GAM_JEOM_RECORD)
        driver.close()
        print(f"{GAM_JEOM_RECORD}: {summary['rows']} rows from {summary['entries']} scripted entries; "
              f"bout {summary['fight'][0]}-{summary['fight'][1]}")
    shutil.rmtree(work, ignore_errors=True)
    del app


if __name__ == "__main__":
    main()
