from __future__ import annotations

import json
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QMessageBox

from karlos_core import catalogo, identidad
from karlos_core.controllers.session_manager import SesionDeOtroDeporte, SessionManager
from karlos_core.models.annotation import Annotation
from karlos_core.utils.config_loader import load_config
from karlos_core.utils.i18n import I18n
from karlos_core.views import dialogo_analisis as da
from karlos_core.views import dialogo_deporte as dd


@pytest.fixture(autouse=True)
def qt():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])


@pytest.fixture
def avisos(monkeypatch):
    vistos: list[str] = []
    monkeypatch.setattr(QMessageBox, "information",
                        staticmethod(lambda *a, **k: vistos.append(str(a[2]))))
    monkeypatch.setattr(QMessageBox, "warning",
                        staticmethod(lambda *a, **k: vistos.append(str(a[2]))))
    return vistos


def _video(carpeta: Path, nombre="COMBATE.mp4", fotogramas=20) -> Path:
    import cv2
    import numpy as np
    ruta = carpeta / nombre
    w = cv2.VideoWriter(str(ruta), cv2.VideoWriter_fourcc(*"mp4v"), 25.0, (64, 48))
    for i in range(fotogramas):
        w.write(np.full((48, 64, 3), i * 10 % 255, dtype=np.uint8))
    w.release()
    return ruta


def _fila(atleta="AKA", ini=5, fin=8):
    return Annotation(athlete=atleta, category="ATTACK", subcategory="HAND TECHNIQUES",
                      technique="Gyaku Tsuki", level="Chudan", f_start=ini, f_end=fin)


def _guardar_como(deporte: str, video: Path, filas=None) -> Path:
    catalogo.establecer(deporte)
    ruta = SessionManager().save_session(
        video_path=str(video), bout_info={"competition_name": deporte}, fight_start=1,
        fight_end=19, records=filas if filas is not None else [_fila()])
    catalogo.olvidar_activo()
    return Path(ruta)


def _controlador(deporte="karate"):
    from karlos_core.controllers.annotation_controller import AnnotationController
    catalogo.establecer(deporte)
    cfg, meta = load_config(deporte)
    return AnnotationController(cfg, meta)


class TestLaEdicion:
    @pytest.mark.parametrize("deporte", ["karate", "taekwondo", "box", "kickboxing"])
    def test_cada_deporte_ofrece_los_tres_analisis_al_inicio(self, deporte):
        assert catalogo.paquete(deporte).tiempo_movimiento()
        catalogo.establecer(deporte)
        cfg, _ = load_config(deporte)
        d = da.DialogoAnalisis(cfg.colors)
        assert set(d._tarjetas) == {da.TIEMPO_MOVIMIENTO, da.TECNICO_TACTICO, da.COMPLETO}
        for tarjeta in d._tarjetas.values():
            assert tarjeta.titulo.text() and "analisis." not in tarjeta.titulo.text()
        assert catalogo.paquete(deporte).nombre in d._deporte.text()

    def test_la_marca(self):
        k = identidad.en_marcha()
        assert (k.nombre, k.version, k.descriptor) == ("Karlos", "1.0.1", "Strike Sports Annotation")
        for idioma in I18n.LANGS:
            assert I18n._STRINGS["stat.gam_jeom"][idioma]


class TestElPasoDelDeporte:
    def _dialogo(self):
        return dd.DialogoDeporte(load_config("karate")[0].colors)

    def test_una_tarjeta_por_deporte_con_su_nombre_y_su_descripcion(self):
        d = self._dialogo()
        assert list(d._tarjetas) == ["karate", "taekwondo", "box", "kickboxing"]
        assert [t.tecla.text() for t in d._tarjetas.values()] == ["1", "2", "3", "4"]
        assert d._tarjetas["karate"].titulo.text() == "Karate"
        assert "WKF 2026" in d._tarjetas["karate"].subtitulo.text()
        assert "World Taekwondo" in d._tarjetas["taekwondo"].subtitulo.text()
        assert "World Boxing" in d._tarjetas["box"].subtitulo.text()
        assert "WAKO" in d._tarjetas["kickboxing"].subtitulo.text()
        assert d.windowTitle() == "Karlos" and "KARLOS" in d._nombre.text()
        assert "Strike Sports Annotation" in d._linea.text() and "1.0.1" in d._linea.text()
        assert d._idioma is not None

    def test_sin_ultimo_deporte_se_marca_el_primero(self):
        assert self._dialogo().deporte == "karate"

    def test_se_preselecciona_el_ultimo_deporte(self):
        identidad.ajustes().setValue(dd.ULTIMO_DEPORTE, "box")
        d = self._dialogo()
        assert d.deporte == "box" and d._tarjetas["box"].elegida

    def test_un_ultimo_deporte_que_ya_no_esta_no_se_preselecciona(self):
        identidad.ajustes().setValue(dd.ULTIMO_DEPORTE, "judo")
        assert self._dialogo().deporte == "karate"

    def test_las_teclas_eligen_y_se_recuerda(self):
        d = self._dialogo()
        QTest.keyClick(d, Qt.Key_2)
        assert d.result() == QDialog.DialogCode.Accepted and d.deporte == "taekwondo"
        assert identidad.ajustes().value(dd.ULTIMO_DEPORTE) == "taekwondo"

    def test_intro_continua_con_el_marcado(self):
        identidad.ajustes().setValue(dd.ULTIMO_DEPORTE, "box")
        d = self._dialogo()
        QTest.keyClick(d, Qt.Key_Return)
        assert d.result() == QDialog.DialogCode.Accepted and d.deporte == "box"

    def test_esc_sale(self):
        d = self._dialogo()
        QTest.keyClick(d, Qt.Key_Escape)
        assert d.result() == QDialog.DialogCode.Rejected
        assert identidad.ajustes().value(dd.ULTIMO_DEPORTE, "") == ""

    @pytest.mark.parametrize("idioma", list(I18n.LANGS))
    def test_no_queda_ninguna_clave_sin_traducir(self, idioma):
        from PySide6.QtWidgets import QLabel
        d = self._dialogo()
        try:
            d._idioma.setCurrentIndex(d._idioma.findData(idioma))
            for w in d.findChildren(QLabel) + [d._entrar, d._salir]:
                assert not any(p in w.text() for p in ("inicio.", "marca.", "analisis.", "deporte."))
        finally:
            I18n().set_lang("pt")

    def test_con_un_solo_deporte_el_paso_se_salta(self, monkeypatch):
        monkeypatch.setattr(catalogo, "registrados", lambda: ("taekwondo",))
        monkeypatch.setattr(dd.DialogoDeporte, "exec",
                            lambda self: pytest.fail("no se pregunta con un solo deporte"))
        assert dd.elegir_deporte() == "taekwondo"

    def test_con_varios_deportes_se_pregunta(self, monkeypatch):
        preguntas = []

        def contestar(self):
            preguntas.append(self)
            self._marcar("box")
            return QDialog.DialogCode.Accepted
        monkeypatch.setattr(dd.DialogoDeporte, "exec", contestar)
        assert dd.elegir_deporte() == "box" and len(preguntas) == 1


class TestElArranque:
    def test_el_analisis_puede_volver_al_deporte(self, monkeypatch):
        deportes = iter(["taekwondo", "box"])
        analisis = iter([da.CODIGO_VOLVER, QDialog.DialogCode.Accepted])
        vistos = []

        def elegir_deporte(self):
            self._marcar(next(deportes))
            return QDialog.DialogCode.Accepted

        def elegir_analisis(self):
            vistos.append((catalogo.activo().id, self._otro_deporte.isHidden()))
            return next(analisis)
        monkeypatch.setattr(dd.DialogoDeporte, "exec", elegir_deporte)
        monkeypatch.setattr(da.DialogoAnalisis, "exec", elegir_analisis)
        assert dd.elegir_inicio() == ("box", da.analisis_por_defecto())
        assert vistos == [("taekwondo", False), ("box", False)]
        assert catalogo.activo().id == "box"

    def test_retroceso_en_el_analisis_vuelve_al_deporte(self):
        d = da.DialogoAnalisis(load_config("karate")[0].colors, con_deporte=True)
        QTest.keyClick(d, Qt.Key_Backspace)
        assert d.result() == da.CODIGO_VOLVER

    def test_salir_en_el_analisis_deja_el_deporte_de_antes(self, monkeypatch):
        catalogo.establecer("karate")
        monkeypatch.setattr(dd.DialogoDeporte, "exec",
                            lambda self: (self._marcar("box"), QDialog.DialogCode.Accepted)[1])
        monkeypatch.setattr(da.DialogoAnalisis, "exec", lambda self: QDialog.DialogCode.Rejected)
        assert dd.elegir_inicio() is None
        assert catalogo.activo().id == "karate"

    def test_main_abre_el_deporte_elegido(self, monkeypatch):
        from karlos_core import main
        monkeypatch.setattr(dd, "elegir_inicio", lambda *a, **k: ("taekwondo", "complete"))
        class AppFalsa:
            setAttribute = staticmethod(lambda *a: None)

            def __init__(self, *a):
                pass

            def __getattr__(self, nombre):
                return lambda *a, **k: 0
        monkeypatch.setattr(main, "QApplication", AppFalsa)
        monkeypatch.setattr("sys.argv", ["karlos"])
        with pytest.raises(SystemExit):
            main.main()
        c = main._anotador[0]
        assert c._sport_meta["id"] == "taekwondo" and catalogo.activo().id == "taekwondo"
        assert c.window.windowTitle() == "Karlos v1.0.1 — Taekwondo"
        c.cerrar()


class TestCambiarDeDeporteDesdeInicio:
    def test_inicio_cierra_el_anotador_y_abre_otro_con_el_nuevo_deporte(self, monkeypatch, tmp_path):
        from karlos_core import main
        primero = main.abrir_anotador("karate")
        video = _video(tmp_path)
        primero._load_sessions_from_folder(str(tmp_path))
        monkeypatch.setattr(dd, "elegir_inicio", lambda *a, **k: ("box", "complete"))
        primero._volver_al_inicio()
        segundo = main._anotador[0]
        assert segundo is not primero
        assert segundo._sport_meta["id"] == "box" and catalogo.activo().id == "box"
        assert primero.al_cambiar_de_deporte is None and not primero.window.isVisible()
        assert segundo.window.windowTitle() == "Karlos v1.0.1 — Boxing"
        assert segundo.export_manager is not primero.export_manager
        assert I18n().t("deporte.descripcion") == catalogo.paquete("box").textos()["deporte.descripcion"]["pt"]
        assert not video.with_suffix(".xlsx").exists()
        segundo.cerrar()

    def test_el_mismo_deporte_cambia_solo_el_analisis(self, monkeypatch):
        from karlos_core import main
        c = main.abrir_anotador("karate")
        cambios = []
        monkeypatch.setattr(dd, "elegir_inicio", lambda *a, **k: ("karate", "time_motion"))
        monkeypatch.setattr(c, "_cambiar_de_analisis", lambda a: cambios.append(a))
        c._volver_al_inicio()
        assert main._anotador[0] is c and cambios == ["time_motion"]
        c.cerrar()

    def test_cancelar_no_cambia_nada(self, monkeypatch):
        from karlos_core import main
        c = main.abrir_anotador("karate")
        monkeypatch.setattr(dd, "elegir_inicio", lambda *a, **k: None)
        c._volver_al_inicio()
        assert main._anotador[0] is c and catalogo.activo().id == "karate"
        c.cerrar()


class TestLaSesionDiceSuDeporte:
    def test_cada_guardado_escribe_el_deporte_y_el_esquema(self, tmp_path):
        ruta = _guardar_como("taekwondo", _video(tmp_path))
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        assert (datos["deporte"], datos["esquema"], datos["programa"]) == ("taekwondo", "1.3", "Karlos 1.0.1")

    @pytest.mark.parametrize("datos, deporte", [
        ({"deporte": "box", "programa": "Karlos Karate 1.2.0"}, "box"),
        ({"programa": "Karlos Karate 1.2.0"}, "karate"),
        ({"programa": "Karlos Taekwondo 1.0.0"}, "taekwondo"),
        ({"programa": "Karlos Boxing 1.0.0"}, "box"),
        ({"programa": "Karlos Kickboxing 6.11.3"}, "kickboxing"),
        ({"deporte": "kickboxing", "programa": "Karlos 1.0.0"}, "kickboxing"),
        ({"programa": "Karlos 1.0.0"}, None),
        ({}, None),
    ])
    def test_el_deporte_del_registro(self, datos, deporte):
        from karlos_core.formato import deporte_del_registro
        assert deporte_del_registro(datos) == deporte

    def test_save_session_no_escribe_encima_de_otro_deporte(self, tmp_path):
        video = _video(tmp_path)
        ruta = _guardar_como("taekwondo", video)
        antes = ruta.read_bytes()
        catalogo.establecer("karate")
        with pytest.raises(SesionDeOtroDeporte):
            SessionManager().save_session(video_path=str(video), bout_info={}, fight_start=None,
                                          fight_end=None, records=[])
        assert not SessionManager.marcar_concluido(str(video))
        assert SessionManager.borrar_anotaciones(str(video)) == 0
        SessionManager().delete_session(str(video))
        assert ruta.read_bytes() == antes

    def test_un_registro_1_2_sin_deporte_se_abre_como_karate(self, tmp_path, avisos):
        video = _video(tmp_path)
        ruta = _guardar_como("karate", video)
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        del datos["deporte"]
        datos.update(esquema="1.2", programa="Karlos Karate 1.2.0")
        ruta.write_text(json.dumps(datos), encoding="utf-8")
        c = _controlador("karate")
        c._load_sessions_from_folder(str(tmp_path))
        c._on_session_selected(0)
        assert c.active_session_idx == 0 and len(c.window.table_view.records) == 1
        assert not avisos
        c._save_session()
        assert json.loads(ruta.read_text(encoding="utf-8"))["deporte"] == "karate"
        c.shortcuts.unregister()


class TestUnRegistroDeOtroDeporteNoSeAbre:
    @pytest.fixture
    def ajeno(self, tmp_path):
        video = _video(tmp_path)
        ruta = _guardar_como("taekwondo", video)
        return video, ruta, ruta.read_bytes()

    def test_la_lista_del_hub_no_lo_carga(self, ajeno, avisos):
        video, ruta, antes = ajeno
        c = _controlador("karate")
        c._load_sessions_from_folder(str(video.parent))
        s = c.sessions[0]
        assert s.annotations == [] and s.bout_metadata == {} and s.status == "Pending"
        assert s.__dict__["_deporte_ajeno"] == "taekwondo"
        assert ruta.read_bytes() == antes
        c.shortcuts.unregister()

    def test_abrirlo_desde_el_hub_avisa_y_no_lo_toca(self, ajeno, avisos):
        video, ruta, antes = ajeno
        c = _controlador("karate")
        c._load_sessions_from_folder(str(video.parent))
        c._on_session_selected(0)
        assert c.active_session_idx == -1 and c._video_path is None
        assert not c.video_manager.is_loaded and c.window.table_view.records == []
        assert avisos and "Taekwondo" in avisos[0] and video.name in avisos[0]
        c._save_session()
        c._on_back_to_hub()
        c.window.close()
        assert ruta.read_bytes() == antes
        c.shortcuts.unregister()

    def test_las_acciones_del_hub_no_lo_tocan(self, ajeno, avisos, monkeypatch):
        video, ruta, antes = ajeno
        c = _controlador("karate")
        c._load_sessions_from_folder(str(video.parent))
        assert c._marcar_concluido(0) is False
        assert c._borrar_anotaciones(0, conservar_paradas=False) == 0
        monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
        c._on_delete_session(0)
        assert ruta.read_bytes() == antes and len(avisos) >= 2
        c.shortcuts.unregister()

    def test_abrir_el_video_suelto_no_lo_carga(self, ajeno, avisos, monkeypatch):
        video, ruta, antes = ajeno
        c = _controlador("karate")
        monkeypatch.setattr("PySide6.QtWidgets.QFileDialog.getOpenFileName",
                            staticmethod(lambda *a, **k: (str(video), "")))
        c._open_video()
        assert c._video_path is None and not c.video_manager.is_loaded
        c._save_session()
        assert ruta.read_bytes() == antes and avisos
        c.shortcuts.unregister()

    def test_importar_un_csv_de_su_video_no_lo_carga(self, ajeno, avisos, monkeypatch):
        video, ruta, antes = ajeno
        catalogo.establecer("karate")
        csv = catalogo.activo().salidas().libro_del_combate()
        datos = tmp = video.parent / "karate.xlsx"
        csv.escribir(tmp, [_fila()], video=str(video), fps=25.0)
        c = _controlador("karate")
        monkeypatch.setattr("PySide6.QtWidgets.QFileDialog.getOpenFileName",
                            staticmethod(lambda *a, **k: (str(datos), "")))
        c._cargar_libro_combate()
        assert c._video_path is None and c.window.table_view.records == []
        c._save_session()
        assert ruta.read_bytes() == antes and avisos
        c.shortcuts.unregister()

    def test_cargar_el_video_por_otro_camino_no_lo_retiene(self, ajeno, avisos):
        video, ruta, antes = ajeno
        c = _controlador("karate")
        c._video_path = str(video)
        c.video_manager.load(str(video))
        assert c._video_path is None and c.window.table_view.records == []
        c._save_session()
        assert ruta.read_bytes() == antes
        c.shortcuts.unregister()

    def test_el_cuaderno_no_se_mueve(self, ajeno):
        video, ruta, antes = ajeno
        catalogo.establecer("karate")
        SessionManager.poner_cuaderno("time_motion")
        try:
            assert SessionManager.migrar_al_cuaderno(str(video)) is False
        finally:
            SessionManager.poner_cuaderno("complete")
        assert ruta.read_bytes() == antes

    def test_con_su_deporte_activo_se_abre_como_siempre(self, ajeno, avisos):
        video, ruta, antes = ajeno
        c = _controlador("taekwondo")
        c._load_sessions_from_folder(str(video.parent))
        c._on_session_selected(0)
        assert c.active_session_idx == 0 and len(c.window.table_view.records) == 1
        assert not avisos
        c.shortcuts.unregister()


class TestUnRegistroSinDeporte:
    @pytest.fixture
    def sin_deporte(self, tmp_path):
        video = _video(tmp_path)
        ruta = _guardar_como("karate", video)
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        for clave in ("deporte", "programa", "esquema"):
            datos.pop(clave)
        ruta.write_text(json.dumps(datos, indent=2), encoding="utf-8")
        return video, ruta, ruta.read_bytes()

    def _respuesta(self, monkeypatch, boton):
        preguntas = []

        def preguntar(*a, **k):
            preguntas.append(a)
            return boton
        monkeypatch.setattr(QMessageBox, "question", staticmethod(preguntar))
        return preguntas

    def test_no_lo_deja_intacto(self, sin_deporte, monkeypatch, avisos):
        video, ruta, antes = sin_deporte
        preguntas = self._respuesta(monkeypatch, QMessageBox.No)
        c = _controlador("karate")
        c._load_sessions_from_folder(str(video.parent))
        c._on_session_selected(0)
        assert len(preguntas) == 1 and preguntas[0][-1] == QMessageBox.No
        assert "Karate" in preguntas[0][2]
        assert c.active_session_idx == -1 and c._video_path is None
        c._save_session()
        c.window.close()
        assert ruta.read_bytes() == antes
        c.shortcuts.unregister()

    def test_si_lo_abre_y_el_guardado_le_pone_el_deporte(self, sin_deporte, monkeypatch, avisos):
        video, ruta, _antes = sin_deporte
        preguntas = self._respuesta(monkeypatch, QMessageBox.Yes)
        c = _controlador("karate")
        c._load_sessions_from_folder(str(video.parent))
        c._on_session_selected(0)
        assert len(preguntas) == 1
        assert c.active_session_idx == 0 and len(c.window.table_view.records) == 1
        c._save_session()
        assert json.loads(ruta.read_text(encoding="utf-8"))["deporte"] == "karate"
        c.shortcuts.unregister()


class TestElCsvDiceSuDeporte:
    def _csv(self, deporte, tmp_path, nombre="c.xlsx"):
        catalogo.establecer(deporte)
        csv = catalogo.activo().salidas().libro_del_combate()
        ruta = tmp_path / nombre
        csv.escribir(ruta, [_fila()], video="x.mp4", fps=30.0, fight_start=1, fight_end=50)
        return csv, ruta

    def test_la_linea_va_despues_del_programa(self, tmp_path):
        from karlos_core.tests.apoyo_libro import celdas
        _csv, ruta = self._csv("taekwondo", tmp_path)
        about = [(f["property"], f["value"]) for f in celdas(ruta)["about"]]
        claves = [k for k, _v in about]
        assert claves.index("program") < claves.index("sport")
        assert dict(about)["sport"] == "taekwondo" and dict(about)["schema_version"] == "2.0"
        assert celdas(ruta)["bouts"][0]["sport"] == "taekwondo"

    def test_se_lee_con_su_deporte(self, tmp_path):
        from karlos_core.tests.apoyo_libro import celdas
        csv, ruta = self._csv("box", tmp_path)
        _cabecera, filas = csv.leer(ruta)
        assert celdas(ruta)["bouts"][0]["sport"] == "box" and len(filas) == 1

    def test_se_rechaza_con_otro_deporte(self, tmp_path):
        _csv, ruta = self._csv("taekwondo", tmp_path)
        catalogo.establecer("karate")
        csv = catalogo.activo().salidas().libro_del_combate()
        with pytest.raises(ValueError) as error:
            csv.leer(ruta)
        assert "Taekwondo" in str(error.value) and "Karate" in str(error.value)

    def test_sin_el_deporte_se_lee_como_antes(self, tmp_path):
        from openpyxl import load_workbook
        csv, ruta = self._csv("karate", tmp_path)
        wb = load_workbook(ruta)
        for fila in wb["about"].iter_rows(min_row=2):
            if fila[0].value == "sport":
                fila[1].value = None
        wb.save(ruta)
        _cabecera, filas = csv.leer(ruta)
        assert len(filas) == 1

    def test_importarlo_en_otro_deporte_avisa(self, tmp_path, avisos, monkeypatch):
        _csv, ruta = self._csv("box", tmp_path)
        c = _controlador("karate")
        monkeypatch.setattr("PySide6.QtWidgets.QFileDialog.getOpenFileName",
                            staticmethod(lambda *a, **k: (str(ruta), "")))
        c._cargar_libro_combate()
        assert c.window.table_view.records == [] and avisos and "Boxing" in avisos[0]
        c.shortcuts.unregister()


@pytest.mark.parametrize("deporte", ["karate", "taekwondo", "box", "kickboxing"])
def test_el_xlsx_dice_el_deporte(deporte, tmp_path):
    from openpyxl import load_workbook
    catalogo.establecer(deporte)
    em = catalogo.activo().salidas().exportador()
    em.set_bout_info({})
    em.set_records([_fila()])
    em.set_sport_id(deporte)
    em.set_fps(30.0)
    em.set_fight_info(1, 50, 49 / 30.0)
    ruta = tmp_path / "c.xlsx"
    em.export_xlsx(str(ruta), force=True)
    from karlos_core.tests.apoyo_libro import celdas
    datos = celdas(ruta)
    about = dict((f["property"], f["value"]) for f in datos["about"])
    assert [f["property"] for f in datos["about"]][:6] == ["file_format", "schema_version", "program", "program_build", "sport", "protocol_name"]
    assert about["sport"] == deporte and datos["bouts"][0]["sport"] == deporte
    assert about["schema_version"] == "2.0" and datos["bouts"][0]["analysis_mode"] == "complete"
