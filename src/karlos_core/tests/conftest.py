import os
import tempfile

_CASA = tempfile.mkdtemp(prefix="karlos_casa_")
os.environ["HOME"] = _CASA
os.environ["USERPROFILE"] = _CASA

import pytest  # noqa: E402
from PySide6 import QtCore  # noqa: E402

_AJUSTES = tempfile.mkdtemp(prefix="karlos_ajustes_")
_QSettingsReal = QtCore.QSettings


class _QSettingsDePrueba(_QSettingsReal):
    def __init__(self, *args, **kwargs):
        if len(args) >= 2 and isinstance(args[0], str) and isinstance(args[1], str):
            ruta = os.path.join(_AJUSTES, f"{args[0]}__{args[1]}.ini")
            super().__init__(ruta, _QSettingsReal.Format.IniFormat, *args[2:], **kwargs)
        else:
            super().__init__(*args, **kwargs)


QtCore.QSettings = _QSettingsDePrueba

for _app in ("KarlosAnnotator", "KarlosKarate"):
    _QSettingsDePrueba("Karlitos", _app).setValue("i18n/language", "pt")

from karlos_ediciones import karate as _karate  # noqa: E402

_karate.poner_en_marcha()


@pytest.fixture(scope="session", autouse=True)
def idioma_fijo():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from karlos_core.utils.i18n import I18n
    I18n().set_lang("pt")
    yield


@pytest.fixture(autouse=True)
def deporte_por_defecto():
    from karlos_core import catalogo
    catalogo.olvidar_activo()
    yield
    catalogo.olvidar_activo()


@pytest.fixture(autouse=True)
def sin_ventanas_de_otras_pruebas():
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication
    yield
    app = QApplication.instance()
    if app is None:
        return
    for w in list(app.topLevelWidgets()):
        try:
            w.hide()
            w.deleteLater()
        except RuntimeError:
            pass
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


@pytest.fixture(autouse=True)
def cuaderno_del_completo():
    from karlos_core.controllers.session_manager import SessionManager
    SessionManager._cuaderno = ""
    yield
    SessionManager._cuaderno = ""


@pytest.fixture(autouse=True)
def analisis_limpio():
    from karlos_core import identidad
    from karlos_core.views.dialogo_analisis import ANALISIS

    def _borrar():
        try:
            identidad.ajustes().remove(ANALISIS)
        except LookupError:
            pass

    _borrar()
    yield
    _borrar()


@pytest.fixture(autouse=True)
def pasadas_aisladas(tmp_path, monkeypatch):
    carpeta = tmp_path / "pasadas"
    from karlos_core.controllers.session_manager import SessionManager
    monkeypatch.setattr(SessionManager, "_GLOBAL_ROUNDS_DIR", carpeta)
    monkeypatch.setattr(SessionManager, "_GLOBAL_ROUNDS_PATH",
                        carpeta / "rounds.json")
    SessionManager._save_rounds({
        "rounds": [{"evaluator_id": "default", "occasion": 1,
                    "label": "Passagem 1", "created": "2026-01-01"}],
        "active_round_index": 0,
    })
    yield


@pytest.fixture
def como_karlos_karate():
    def poner():
        from karlos_ediciones import karate
        return karate.EDICION
    return poner
