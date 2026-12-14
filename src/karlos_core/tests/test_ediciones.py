from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from karlos_core import catalogo, identidad
from karlos_core.catalogo import Catalogo
from karlos_ediciones import karlos

SRC = Path(__file__).resolve().parents[2]


def test_la_suite_corre_con_karlos_y_el_karate_por_defecto():
    assert identidad.en_marcha() is karlos.EDICION
    assert [id for id, _ in identidad.en_marcha().deportes] == ["karate", "taekwondo", "box", "kickboxing"]
    assert catalogo.registrados() == ("karate", "taekwondo", "box", "kickboxing")
    assert catalogo.activo().id == "karate"


def test_karlos_registra_los_cuatro_deportes():
    c = Catalogo()
    karlos.EDICION.registrar_en(c)
    assert c.registrados() == ("karate", "taekwondo", "box", "kickboxing")
    assert [c.paquete(d).nombre for d in c.registrados()] == ["Karate", "Taekwondo", "Boxing", "Kickboxing"]


def test_la_identidad_de_karlos():
    k = karlos.EDICION
    assert (k.nombre, k.version, k.identificador) == ("Karlos", "1.0.1", "com.karlitos.karlos")
    assert k.descriptor == "Strike Sports Annotation"
    assert k.ajustes == ("Karlitos", "Karlos")
    assert k.carpeta == Path.home() / ".karlos"
    assert identidad.programa() == "Karlos 1.0.1"


@pytest.mark.parametrize("modulo", ["karate", "taekwondo", "boxing"])
def test_ya_no_hay_ediciones_de_un_solo_deporte(modulo):
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module(f"karlos_ediciones.{modulo}")
    assert not (SRC / f"arrancar_karlos_{modulo}.py").exists()


def test_el_nombre_la_version_y_el_lema_estan_en_un_solo_sitio():
    import karlos_core
    assert not hasattr(karlos_core, "__version__")
    for paquete in ("karlos_karate.karate_config", "karlos_taekwondo.taekwondo_config",
                    "karlos_boxing.boxing_config", "karlos_kickboxing.kickboxing_config"):
        app = importlib.import_module(paquete).SPORT_CONFIG.get("app", {})
        assert "name" not in app and "version" not in app
    donde = [p.relative_to(SRC).as_posix() for p in SRC.rglob("*.py")
             if "tests" not in p.parts and "Strike Sports Annotation" in p.read_text(encoding="utf-8")]
    assert donde == ["karlos_ediciones/karlos.py"]


def test_poner_la_misma_edicion_otra_vez_no_hace_nada():
    antes = catalogo.registrados()
    karlos.poner_en_marcha()
    assert catalogo.registrados() == antes


def test_un_programa_es_una_sola_edicion():
    from dataclasses import replace
    otra = replace(karlos.EDICION, nombre="Otra")
    with pytest.raises(RuntimeError, match="una sola edición"):
        identidad.poner_en_marcha(otra)
    assert identidad.en_marcha() is karlos.EDICION


def test_sin_edicion_el_programa_no_arranca(monkeypatch, capsys):
    from karlos_core import main as M
    monkeypatch.setattr(identidad, "_en_marcha", None)
    with pytest.raises(SystemExit) as fin:
        M.main()
    assert fin.value.code == 2
    assert "karlos_ediciones.karlos" in capsys.readouterr().err


def test_los_ajustes_son_los_de_la_edicion_en_marcha():
    assert identidad.ajustes().fileName().endswith("Karlitos__Karlos.ini")


def test_poner_karlos_en_marcha(tmp_path, monkeypatch):
    from dataclasses import replace

    from karlos_core.controllers.session_manager import SessionManager
    from karlos_core.utils import app_logging
    for objeto, nombre in ((app_logging, "LOG_DIR"), (app_logging, "LOG_FILE"),
                           (SessionManager, "_GLOBAL_ROUNDS_DIR"),
                           (SessionManager, "_GLOBAL_ROUNDS_PATH")):
        monkeypatch.setattr(objeto, nombre, getattr(objeto, nombre))
    ed = replace(karlos.EDICION, carpeta=tmp_path / "karlos")
    nuevo_catalogo = Catalogo()
    monkeypatch.setattr(identidad, "CATALOGO", nuevo_catalogo)
    monkeypatch.setattr(identidad, "_en_marcha", None)
    identidad.poner_en_marcha(ed)
    assert identidad.en_marcha() is ed
    assert nuevo_catalogo.registrados() == ("karate", "taekwondo", "box", "kickboxing")
    carpeta = tmp_path / "karlos"
    assert app_logging.LOG_DIR == carpeta / "logs"
    assert app_logging.LOG_FILE == carpeta / "logs" / "karlos.log"
    assert SessionManager._GLOBAL_ROUNDS_PATH == carpeta / "rounds.json"


@pytest.mark.parametrize("deporte, nombre", [("karate", "Karate"), ("taekwondo", "Taekwondo"),
                                             ("box", "Boxing"), ("kickboxing", "Kickboxing")])
def test_la_ventana_dice_karlos_y_el_deporte_activo(deporte, nombre):
    from PySide6.QtWidgets import QApplication

    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.main_window import MainWindow
    QApplication.instance() or QApplication([])
    catalogo.establecer(deporte)
    cfg, meta = load_config(deporte)
    w = MainWindow(cfg, meta)
    assert w.windowTitle() == f"Karlos v1.0.1 — {nombre}"
    assert "KARLOS" in w._title_lbl.text() and nombre in w._title_lbl.text()
    w.close()


def test_el_hub_ofrece_volver_al_inicio_sin_un_boton_de_deporte_propio():
    from PySide6.QtWidgets import QApplication

    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.main_window import MainWindow
    QApplication.instance() or QApplication([])
    cfg, meta = load_config("karate")
    w = MainWindow(cfg, meta)
    assert not hasattr(w.project_hub, "_change_sport_btn")
    assert not w.project_hub._btn_inicio.isHidden()
    w.close()


def test_un_lanzador_y_un_par_de_specs():
    assert (SRC / "arrancar_karlos.py").read_text(encoding="utf-8").startswith(
        "from karlos_ediciones.karlos import arrancar")
    for nombre in ("karlos_macos.spec", "karlos_windows.spec"):
        texto = (SRC / nombre).read_text(encoding="utf-8")
        assert "from karlos_ediciones.karlos import EDICION" in texto
        assert "arrancar_karlos.py" in texto
        for paquete in ("karlos_karate", "karlos_taekwondo", "karlos_boxing", "karlos_kickboxing"):
            assert f"'{paquete}'" in texto
    for viejo in ("karlos_karate_macos.spec", "karlos_karate_windows.spec"):
        assert not (SRC / viejo).exists()
    mac = (SRC / "karlos_macos.spec").read_text(encoding="utf-8")
    assert "bundle_identifier=EDICION.identificador" in mac
    assert "'LSMinimumSystemVersion': '13.0'" in mac


def test_el_autodiagnostico_sale_en_ingles(capsys, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QApplication
    from karlos_core import main
    QApplication.instance() or QApplication([])
    monkeypatch.delenv("KARLOS_DIAG_VIDEO", raising=False)
    destino = tmp_path / "diagnostics.txt"
    monkeypatch.setenv("KARLOS_DIAG_FILE", str(destino))
    main.diagnostico()
    salida = capsys.readouterr().out
    for nombre in ("OpenCV", "video backends", "external video", "exact frame", "codebook",
                   "xlsx export", "interface"):
        assert f"  {nombre}" in salida
    assert "All checks passed." in salida or "FAILED: " in salida
    escrito = destino.read_text(encoding="utf-8")
    assert escrito.splitlines()[0] == "KARLOS — diagnostics"
    for resto in ("vídeo", "livro", "não", "dentro", "lectores", "interfaz", "Todo en orden", "FALLA"):
        assert resto not in salida and resto not in escrito
