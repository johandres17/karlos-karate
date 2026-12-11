from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from karlos_core import catalogo
from karlos_core.utils.i18n import I18n
from karlos_core.views import dialogo_deporte
from karlos_libre import protocolo as pr
from karlos_libre.studio import STUDIO


@pytest.fixture(autouse=True)
def catalogo_intacto():
    estado = catalogo.CATALOGO.estado()
    yield
    catalogo.CATALOGO.reponer(estado)


def _dialogo():
    d = dialogo_deporte.DialogoDeporte(dialogo_deporte._colores("karate"))
    d.show()
    QApplication.processEvents()
    return d


def test_la_quinta_tarjeta_es_studio():
    d = _dialogo()
    assert d._orden()[-1] == "custom" and len(d._orden()) == 5
    assert "custom" not in dialogo_deporte.deportes_de_fabrica()
    assert d._tarjeta_studio is not None
    assert len(I18n().t("studio.subtitulo").split()) <= 6
    QTest.keyClick(d, Qt.Key_5)
    assert d.result() == QDialog.DialogCode.Accepted and d.deporte == "custom"


def test_elegir_studio_abre_la_lista_y_vuelve_si_se_cancela(monkeypatch):
    vistas = []

    def exec_falso(self):
        vistas.append(self)
        if len(vistas) <= 2:
            self._elegir("custom")
            return QDialog.DialogCode.Accepted
        return QDialog.DialogCode.Rejected

    respuestas = iter([None, STUDIO.activar(pr.ejemplo())])
    catalogo.CATALOGO.retirar("custom")
    monkeypatch.setattr(dialogo_deporte.DialogoDeporte, "exec", exec_falso)
    monkeypatch.setattr(STUDIO, "elegir", lambda *a, **k: next(respuestas))
    assert dialogo_deporte.elegir_deporte() == "custom"
    assert len(vistas) == 2


def test_cancelar_el_inicio_deja_el_catalogo_como_estaba(monkeypatch):
    antes = list(catalogo.registrados())
    monkeypatch.setattr(dialogo_deporte, "elegir_deporte",
                        lambda *a, **k: STUDIO.activar(pr.ejemplo()))
    from karlos_core.views import dialogo_analisis
    monkeypatch.setattr(dialogo_analisis, "elegir_al_inicio", lambda *a, **k: None)
    assert dialogo_deporte.elegir_inicio() is None
    assert list(catalogo.registrados()) == antes
