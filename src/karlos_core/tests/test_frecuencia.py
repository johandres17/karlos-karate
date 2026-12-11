from __future__ import annotations

import random
from pathlib import Path
from unittest.mock import MagicMock, patch

import cv2
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from karlos_core.models.technique import VideoConfig
from karlos_core.utils import frecuencia

VARIABLE = str(Path(__file__).parent / "datos" / "frecuencia_variable.mp4")
FPS = 30000 / 1001

VIDEO_CONFIG = VideoConfig(
    speed_options=[0.5, 1.0, 2.0], speed_labels=["0.5x", "1x", "2x"],
    default_speed_index=1, wheel_step_small=1, wheel_step_medium=5,
    wheel_step_large=10, wheel_threshold_small=120,
    wheel_threshold_medium=360, wheel_threshold_large=720,
)


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def constante(tmp_path_factory):
    path = tmp_path_factory.mktemp("frecuencia") / "constante.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30.0, (64, 48))
    for i in range(90):
        writer.write(np.full((48, 64, 3), i * 2 % 255, dtype=np.uint8))
    writer.release()
    return str(path)


def _manager():
    from karlos_core.controllers.video_manager import VideoManager
    return VideoManager(VIDEO_CONFIG)


def _dobles(n: int, cada: int):
    tiempos = [(i + i // cada) / FPS for i in range(n)]
    fps = (n - 1) / tiempos[-1]
    return tiempos, fps


class TestAnalizar:
    def test_tiempos_regulares_no_descolocan_ninguno(self):
        tiempos = [i / FPS for i in range(18000)]
        medida = frecuencia.analizar(tiempos, [i % 250 == 0 for i in range(18000)], FPS)
        assert (medida.medidos, medida.descolocados, medida.claves) == (18000, 0, 72)
        assert medida.claves_descolocadas == 0 and not medida.variable
        assert not medida.salto_en_riesgo and medida.desvio_max_s < 1e-9

    def test_los_milisegundos_redondeados_no_cuentan(self):
        tiempos = [round(i / FPS, 3) for i in range(18000)]
        medida = frecuencia.analizar(tiempos, [False] * 18000, FPS)
        assert medida.descolocados == 0 and medida.desvio_max_s < 0.00051

    def test_un_origen_distinto_de_cero_no_cambia_nada(self):
        for origen in (0.0667, 1.001, 3600.5, -1.001):
            tiempos = [origen + i / FPS for i in range(6000)]
            medida = frecuencia.analizar(tiempos, [False] * 6000, FPS)
            assert medida.descolocados == 0

    def test_el_orden_de_llegada_no_importa(self):
        tiempos, fps = _dobles(3000, 97)
        claves = [i % 250 == 0 for i in range(3000)]
        directa = frecuencia.analizar(tiempos, claves, fps)
        pares = list(zip(tiempos, claves))
        random.Random(7).shuffle(pares)
        barajada = frecuencia.analizar([t for t, _ in pares], [c for _, c in pares], fps)
        assert barajada == directa

    def test_los_fotogramas_de_doble_duracion_se_cuentan(self):
        tiempos, fps = _dobles(6000, 97)
        claves = [i % 250 == 0 for i in range(6000)]
        medida = frecuencia.analizar(tiempos, claves, fps)
        esperados = [i for i, t in enumerate(tiempos) if int(fps * t + 0.5) != i]
        assert esperados[0] > 0
        assert medida.descolocados == len(esperados) > 0
        assert medida.claves == 24
        assert medida.claves_descolocadas == sum(1 for i in esperados if i % 250 == 0) > 0
        assert medida.variable and medida.salto_en_riesgo
        assert 0.02 < medida.desvio_max_s < 0.05
        assert medida.proporcion == pytest.approx(len(esperados) / 6000)

    def test_sin_claves_descolocadas_el_salto_no_se_da_por_arriesgado(self):
        tiempos = [i / FPS for i in range(600)]
        tiempos[350] += 0.6 / FPS
        medida = frecuencia.analizar(tiempos, [i % 100 == 0 for i in range(600)], FPS)
        assert medida.descolocados == 1 and medida.claves_descolocadas == 0
        assert medida.variable and not medida.salto_en_riesgo

    def test_sin_claves_conocidas_el_salto_se_da_por_arriesgado(self):
        tiempos, fps = _dobles(600, 7)
        medida = frecuencia.analizar(tiempos, [False] * 600, fps)
        assert medida.claves == 0 and medida.variable and medida.salto_en_riesgo

    def test_con_pocos_datos_no_hay_medida(self):
        assert frecuencia.analizar([], [], FPS) is None
        assert frecuencia.analizar([0.0], [True], FPS) is None
        assert frecuencia.analizar([0.0, 0.03], [True, False], 0.0) is None
        assert frecuencia.analizar([0.0, 0.03], [True], FPS) is None


class TestMedir:
    def test_un_video_de_frecuencia_constante_se_mide_entero(self, constante):
        medida = frecuencia.medir(constante)
        assert medida is not None and not medida.variable
        assert (medida.medidos, medida.anunciados, medida.completa) == (90, 90, True)
        assert medida.metodo == "packets" and medida.fps == pytest.approx(30.0)

    def test_el_video_de_frecuencia_variable_se_reconoce(self):
        medida = frecuencia.medir(VARIABLE)
        assert medida is not None and medida.variable and medida.salto_en_riesgo
        assert (medida.medidos, medida.anunciados, medida.claves) == (120, 120, 10)
        assert medida.descolocados >= 20 and medida.claves_descolocadas >= 1
        assert 0.01 < medida.desvio_max_s < 0.05

    def test_decodificando_se_cuenta_lo_mismo(self):
        por_paquetes = frecuencia.medir(VARIABLE)
        decodificando = frecuencia.medir_decodificando(VARIABLE)
        assert decodificando.metodo == "decoding" and decodificando.completa
        assert decodificando.medidos == por_paquetes.medidos
        assert decodificando.descolocados == por_paquetes.descolocados
        assert decodificando.desvio_max_s == pytest.approx(por_paquetes.desvio_max_s, abs=1e-6)

    def test_si_los_paquetes_no_son_fiables_se_decodifica(self, constante, monkeypatch):
        monkeypatch.setattr(frecuencia, "_fiable", lambda *a: False)
        medida = frecuencia.medir(constante)
        assert medida is not None and medida.metodo == "decoding"
        assert medida.medidos == 90 and not medida.variable

    def test_sin_tiempos_utiles_no_hay_medida_ni_aviso(self, constante, monkeypatch):
        ceros = ([0.0] * 90, [i % 30 == 0 for i in range(90)], 30.0, 90, True)
        monkeypatch.setattr(frecuencia, "_leer", lambda *a, **k: ceros)
        assert frecuencia.medir(constante) is None
        assert frecuencia.medir_decodificando(constante) is None

    def test_con_el_tiempo_agotado_la_medida_es_parcial(self, monkeypatch):
        monkeypatch.setattr(frecuencia, "_CADA", 64)
        medida = frecuencia.medir(VARIABLE, presupuesto_s=-1.0)
        assert medida is not None and not medida.completa
        assert medida.medidos == 64 - frecuencia._COLA and medida.variable

    def test_un_archivo_que_no_es_video_no_se_mide(self, tmp_path):
        falso = tmp_path / "no_es_video.mp4"
        falso.write_text("esto no es un vídeo")
        assert frecuencia.medir(str(falso)) is None
        assert frecuencia.medir(str(tmp_path / "no_existe.mp4")) is None


class TestAlCargar:
    def _cargar(self, ruta):
        with patch("karlos_core.controllers.video_manager.QMediaPlayer", MagicMock()), \
             patch("karlos_core.controllers.video_manager.QAudioOutput", MagicMock()):
            manager = _manager()
            avisos = []
            manager.video_aviso.connect(lambda path, medida: avisos.append((path, medida)))
            assert manager.load(ruta)
            medida = manager.frecuencia
            manager.release()
            return avisos, medida, manager

    def test_un_video_constante_no_avisa(self, constante):
        avisos, medida, manager = self._cargar(constante)
        assert avisos == [] and medida is not None and not medida.variable
        assert manager.frecuencia is None

    def test_un_video_variable_avisa_una_vez_con_su_medida(self):
        avisos, medida, _ = self._cargar(VARIABLE)
        assert len(avisos) == 1
        assert avisos[0] == (VARIABLE, medida) and medida.variable

    @pytest.mark.parametrize("deporte", ["taekwondo", "box", "kickboxing", "custom"])
    def test_el_aviso_variable_es_el_mismo_con_cualquier_deporte(self, deporte):
        from karlos_core import catalogo
        from karlos_core.controllers.video_manager import mensaje_frecuencia

        estado = catalogo.CATALOGO.estado()
        try:
            catalogo.establecer("karate")
            avisos_antes, medida_antes, _ = self._cargar(VARIABLE)
            texto_antes = mensaje_frecuencia(VARIABLE, medida_antes)
            if deporte == "custom":
                from karlos_libre import protocolo
                from karlos_libre.studio import STUDIO
                STUDIO.activar(protocolo.ejemplo())
            catalogo.establecer(deporte)
            avisos, medida, _ = self._cargar(VARIABLE)
            assert catalogo.activo().id == deporte
            assert len(avisos) == 1 and medida.variable
            assert avisos == avisos_antes and medida == medida_antes
            assert mensaje_frecuencia(VARIABLE, medida) == texto_antes
        finally:
            catalogo.CATALOGO.reponer(estado)

    def test_el_aviso_no_impide_trabajar_con_el_video(self):
        with patch("karlos_core.controllers.video_manager.QMediaPlayer", MagicMock()), \
             patch("karlos_core.controllers.video_manager.QAudioOutput", MagicMock()):
            manager = _manager()
            assert manager.load(VARIABLE)
            assert manager.total_frames == 120 and manager.goto(60)
            assert manager.current_frame == 60
            manager.release()

    def test_si_la_medida_falla_el_video_se_carga_igual(self, constante, monkeypatch):
        monkeypatch.setattr(frecuencia, "medir", lambda *a, **k: None)
        avisos, medida, _ = self._cargar(constante)
        assert avisos == [] and medida is None


class TestElAviso:
    CLAVES = ("video.frecuencia_variable", "video.frecuencia_salto",
              "video.frecuencia_parcial", "video.frecuencia_convertir",
              "dialog.video_aviso")

    def test_los_textos_estan_en_las_seis_lenguas(self):
        from karlos_core.utils.i18n import I18n
        for clave in self.CLAVES:
            textos = I18n._STRINGS[clave]
            assert set(textos) == set(I18n.LANGS)
            assert all(textos[lengua].strip() for lengua in I18n.LANGS)

    def test_los_textos_llevan_los_mismos_datos_en_todas(self):
        import re
        from karlos_core.utils.i18n import I18n
        for clave in self.CLAVES:
            campos = {lengua: sorted(re.findall(r"\{(\w+)\}", texto))
                      for lengua, texto in I18n._STRINGS[clave].items()}
            assert len({tuple(c) for c in campos.values()}) == 1

    def test_el_mensaje_dice_cuantos_y_avisa_del_salto(self):
        from karlos_core.controllers.video_manager import mensaje_frecuencia
        medida = frecuencia.medir(VARIABLE)
        texto = mensaje_frecuencia(VARIABLE, medida)
        assert VARIABLE in texto
        assert f"{medida.descolocados} de {medida.medidos} fotogramas" in texto
        assert "um salto para um fotograma" in texto
        assert "Só foram medidos" not in texto
        assert "Converta o vídeo para frequência constante" in texto

    def test_sin_claves_descolocadas_el_mensaje_no_habla_del_salto(self):
        from karlos_core.controllers.video_manager import mensaje_frecuencia
        tiempos = [i / FPS for i in range(600)]
        tiempos[350] += 0.6 / FPS
        medida = frecuencia.analizar(tiempos, [i % 100 == 0 for i in range(600)], FPS)
        texto = mensaje_frecuencia("combate.mp4", medida)
        assert "1 de 600 fotogramas" in texto and "um salto" not in texto

    def test_la_medida_parcial_se_dice(self):
        from karlos_core.controllers.video_manager import mensaje_frecuencia
        tiempos, fps = _dobles(600, 7)
        medida = frecuencia.analizar(tiempos, [False] * 600, fps, completa=False)
        assert "Só foram medidos os primeiros 600 fotogramas." in mensaje_frecuencia("c.mp4", medida)

    def test_el_anotador_abre_el_aviso_sin_bloquear(self):
        from karlos_core.utils.config_loader import load_config
        from karlos_core.controllers.annotation_controller import AnnotationController
        config, meta = load_config("karate")
        c = AnnotationController(config, meta)
        c.aplicar_modo_inicial()
        c.show()
        medida = frecuencia.medir(VARIABLE)
        c.video_manager.video_aviso.emit(VARIABLE, medida)
        QApplication.processEvents()
        aviso = c._aviso_de_video
        from PySide6.QtWidgets import QMessageBox
        assert aviso.isVisible() and aviso.icon() == QMessageBox.Icon.Warning
        assert aviso.parent() is c.window
        assert f"{medida.descolocados} de {medida.medidos}" in aviso.text()
        aviso.close()
