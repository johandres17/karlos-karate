from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "examples" / "illustrative_bout"
FPS = 30000 / 1001
QUESTIONS: list[str] = []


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


def start() -> None:
    sys.path.insert(0, str(ROOT / "src"))
    from PySide6.QtWidgets import QApplication, QMessageBox

    QApplication.instance() or QApplication([])
    QMessageBox.question = staticmethod(lambda *a, **k: QUESTIONS.append(str(a[2] if len(a) > 2 else a))
                                        or QMessageBox.StandardButton.Yes)
    QMessageBox.warning = staticmethod(lambda *a, **k: QUESTIONS.append(" | ".join(str(x) for x in a[1:])))
    QMessageBox.information = staticmethod(lambda *a, **k: QUESTIONS.append(" | ".join(str(x) for x in a[1:])))
    from karlos_ediciones import karlos

    karlos.poner_en_marcha()
    from karlos_core.utils.i18n import I18n

    I18n().set_lang("en")


def activate(stored: dict):
    from karlos_core import catalogo

    if stored.get("protocolo"):
        from karlos_libre.studio import STUDIO

        STUDIO.activar(stored["protocolo"])
    return catalogo.establecer(stored.get("deporte") or "karate")


def export(session_path: Path, out: Path, fps: float) -> bool:
    from types import SimpleNamespace

    from karlos_core.controllers.anotador.exportacion import ExportacionMixin
    from karlos_core.controllers.session_manager import SessionManager
    from karlos_core.models.state import FightSession
    from karlos_core.utils.i18n import I18n

    stored = json.loads(Path(session_path).read_text(encoding="utf-8"))
    activate(stored)
    video = stored.get("video_path") or Path(session_path).with_suffix(".mp4").name

    class Exporter(ExportacionMixin):
        def __init__(self):
            self.session_manager = SimpleNamespace(load_session=lambda path: copy.deepcopy(stored)
                                                   if path == video else None)
            self._video_path = None
            self._i18n = I18n()
            self.window = None

    session = FightSession(id=1, video_path=video, status="Completed", fps=fps,
                           annotations=[SessionManager.annotation_from_dict(a) for a in stored.get("annotations", [])],
                           bout_metadata=dict(stored.get("bout_info") or {}))
    first, last = stored.get("fight_start"), stored.get("fight_end")
    duration = abs(last - first) / fps if first is not None and last is not None else None
    return Exporter()._export_session(session, out, fight_start=first, fight_end=last, fight_duration=duration)


def main() -> None:
    folder = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else FOLDER
    fps = float(sys.argv[2]) if len(sys.argv) > 2 else FPS
    isolate()
    start()
    for path in sorted(folder.glob("*.karlos")):
        target = path.with_suffix(".xlsx")
        if not export(path, target, fps):
            sys.exit(f"{target.name} was not written: {QUESTIONS[-3:]}")
        print(f"{target.name}: written from {path.name} at {fps:.6f} frames/s")
    print(f"questions or warnings of the program: {QUESTIONS}")


if __name__ == "__main__":
    main()
