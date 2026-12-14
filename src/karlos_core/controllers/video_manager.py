from __future__ import annotations

from pathlib import Path
from typing import Optional

from collections import OrderedDict

import cv2
import numpy as np
import logging
import os
import time

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

_log = logging.getLogger(__name__)


def _ram_total() -> int:
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (AttributeError, ValueError, OSError):
        pass
    try:
        import ctypes

        class _Mem(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        info = _Mem()
        info.dwLength = ctypes.sizeof(_Mem)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info))
        return int(info.ullTotalPhys)
    except Exception:
        return 0


def _techo_de_cache() -> int:
    ram = _ram_total()
    if ram <= 0:
        return 192 * 1024 * 1024
    techo = int(ram * 0.04)
    techo = max(96 * 1024 * 1024, min(384 * 1024 * 1024, techo))
    _log.info("Caché de fotogramas: %d MB (RAM %.1f GB)",
              techo // (1024 * 1024), ram / 1e9)
    return techo

from karlos_core.models.technique import VideoConfig
from karlos_core.utils import frecuencia


def mensaje_no_abre(path: str) -> str:
    from karlos_core.utils.i18n import I18n
    return I18n().t("video.nao_abre", path=path)


def mensaje_sin_frames(path: str, lector: str, n: int) -> str:
    from karlos_core.utils.i18n import I18n
    return I18n().t("video.sem_frames", path=path, leitor=(lector or "?"), n=str(n))


def mensaje_frecuencia(path: str, medida: "frecuencia.Frecuencia") -> str:
    from karlos_core.utils.i18n import I18n
    i18n = I18n()
    partes = [i18n.t("video.frecuencia_variable", path=path,
                     n=str(medida.descolocados), total=str(medida.medidos),
                     pct=f"{100 * medida.proporcion:.1f}",
                     desvio=f"{medida.desvio_max_s:.3f}")]
    if medida.salto_en_riesgo:
        partes.append(i18n.t("video.frecuencia_salto"))
    if not medida.completa:
        partes.append(i18n.t("video.frecuencia_parcial", total=str(medida.medidos)))
    partes.append(i18n.t("video.frecuencia_convertir"))
    return "\n\n".join(partes)


class VideoManager(QObject):
    frame_changed = Signal(int)
    playback_toggled = Signal(bool)
    video_loaded = Signal(int, float)
    video_error = Signal(str)
    video_aviso = Signal(str, object)

    def __init__(
        self,
        video_config: VideoConfig,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._config = video_config
        self._cap: Optional[cv2.VideoCapture] = None
        self._total_frames: int = 0
        self._fps: float = 30.0
        self._current_frame: int = 0
        self._playing: bool = False
        self._speed: float = 1.0
        self._bgr: Optional[np.ndarray] = None
        self._frecuencia: Optional[frecuencia.Frecuencia] = None

        self.fight_start: Optional[int] = None
        self.fight_end: Optional[int] = None

        self.ann_start: Optional[int] = None
        self.ann_end: Optional[int] = None

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.timeout.connect(self._advance)

        self._play_epoch: float = 0.0
        self._play_start_frame: int = 0

        self._pos_lectura: int = 0
        self._SALTO_MAX = 60
        self._RUIDO_RUEDA = 40
        self._PRERRELLENO = 48
        self._cache: "OrderedDict[int, np.ndarray]" = OrderedDict()
        self._cache_bytes: int = 0
        self._CACHE_MAX_BYTES = _techo_de_cache()

        self._arrastre_destino: Optional[int] = None
        self._arrastre_timer = QTimer(self)
        self._arrastre_timer.setSingleShot(True)
        self._arrastre_timer.timeout.connect(self._aplicar_arrastre)

        self._wheel_accumulator: float = 0.0
        self._wheel_timer = QTimer(self)
        self._wheel_timer.setSingleShot(True)
        self._wheel_timer.timeout.connect(self._flush_wheel)

        self._audio_output = QAudioOutput(self)
        self._audio_output.setVolume(0.8)
        self._media_player = QMediaPlayer(self)
        self._media_player.setAudioOutput(self._audio_output)
        self._media_player.errorOccurred.connect(self._on_media_error)
        self._media_duration_ms: int = 0
        self._audio_muted: bool = False
        self._volume: float = 0.8
        self._last_seek_frame: int = -1


    @property
    def total_frames(self) -> int:
        return self._total_frames

    @property
    def total_duration_s(self) -> float:
        if self._fps > 0:
            return self._total_frames / self._fps
        return 0.0

    @property
    def fps(self) -> float:
        return self._fps

    @property
    def current_frame(self) -> int:
        return self._current_frame

    @property
    def is_playing(self) -> bool:
        return self._playing

    @property
    def is_loaded(self) -> bool:
        return self._cap is not None and self._cap.isOpened()

    @property
    def current_bgr(self) -> Optional[np.ndarray]:
        return self._bgr

    @property
    def frecuencia(self) -> Optional[frecuencia.Frecuencia]:
        return self._frecuencia


    def load(self, path: str | Path) -> bool:
        self._release()
        path_str = str(path)
        self._cap = cv2.VideoCapture(path_str)
        if not self._cap.isOpened():
            self._cap = None
            self.video_error.emit(mensaje_no_abre(path_str))
            return False

        self._total_frames = int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self._fps = self._cap.get(cv2.CAP_PROP_FPS) or 30.0
        lector = self._cap.getBackendName()
        self.ann_start = None
        self.ann_end = None
        self.fight_start = None
        self.fight_end = None
        if self._total_frames <= 0 or not self._goto(0):
            motivo = mensaje_sin_frames(path_str, lector, self._total_frames)
            self._release()
            self.video_error.emit(motivo)
            return False
        self.video_loaded.emit(self._total_frames, self._fps)

        self._media_player.setSource(QUrl.fromLocalFile(path_str))
        self._media_duration_ms = 0
        self._media_player.setPosition(0)

        self._frecuencia = frecuencia.medir(path_str, frecuencia.PRESUPUESTO_S)
        medida = self._frecuencia
        if medida is None:
            _log.info("No se midieron los tiempos de los fotogramas de %s", path_str)
        elif medida.variable:
            _log.warning("Frecuencia variable en %s: %d de %d fotogramas descolocados, "
                         "%d de %d claves, desvío máximo %.3f s", path_str,
                         medida.descolocados, medida.medidos,
                         medida.claves_descolocadas, medida.claves,
                         medida.desvio_max_s)
            self.video_aviso.emit(path_str, medida)
        elif not medida.completa:
            _log.info("Solo se midieron los tiempos de los primeros %d fotogramas de %s",
                      medida.medidos, path_str)

        return True

    def release(self) -> None:
        self.stop()
        self._release()

    def _release(self) -> None:
        self._media_player.stop()
        self._media_player.setSource(QUrl())
        self._media_duration_ms = 0
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        self._total_frames = 0
        self._fps = 30.0
        self._current_frame = 0
        self._bgr = None
        self._frecuencia = None
        self._olvidar()


    def goto(self, frame_idx: int) -> bool:
        return self._goto(frame_idx)

    def _goto(self, frame_idx: int) -> bool:
        if not self.is_loaded:
            return False
        frame_idx = max(0, min(frame_idx, self._total_frames - 1))
        if frame_idx == self._current_frame and self._bgr is not None:
            return True
        frame = self._leer(frame_idx)
        if frame is None:
            return False
        self._current_frame = frame_idx
        self._bgr = frame
        self.frame_changed.emit(frame_idx)

        self._sync_audio_to_frame()

        if self._playing:
            self._play_epoch = time.monotonic()
            self._play_start_frame = frame_idx

        return True


    def _guardar(self, idx: int, frame) -> None:
        if idx in self._cache:
            return
        self._cache[idx] = frame
        self._cache_bytes += frame.nbytes
        while self._cache_bytes > self._CACHE_MAX_BYTES and len(self._cache) > 1:
            _, viejo = self._cache.popitem(last=False)
            self._cache_bytes -= viejo.nbytes

    def _leer(self, objetivo: int, reintento: bool = False):
        guardado = self._cache.get(objetivo)
        if guardado is not None:
            self._cache.move_to_end(objetivo)
            return guardado

        salto = (objetivo - self._pos_lectura
                 if self._pos_lectura >= 0 else None)
        if salto is not None and 0 <= salto <= self._SALTO_MAX:
            for _ in range(salto):
                if not self._cap.grab():
                    self._pos_lectura = -1
                    return None
                self._pos_lectura += 1
        else:
            desde = objetivo
            if salto is not None and -self._SALTO_MAX <= salto < 0:
                desde = max(0, objetivo - self._PRERRELLENO)
            if not self._sembrar(desde, objetivo):
                return None
            while self._pos_lectura < objetivo:
                ok, previo = self._cap.read()
                if not ok:
                    self._pos_lectura = -1
                    return None
                if not self._donde_dice_estar(self._pos_lectura + 1):
                    self._pos_lectura = -1
                    return None if reintento else self._leer(objetivo, True)
                self._guardar(self._pos_lectura, previo)
                self._pos_lectura += 1

        ok, frame = self._cap.read()
        if not ok:
            self._pos_lectura = -1
            return None

        if not self._donde_dice_estar(objetivo + 1):
            self._pos_lectura = -1
            if reintento:
                _log.warning("El decodificador no entrega el fotograma %d "
                             "ni resembrando; no se muestra nada.", objetivo)
                return None
            _log.info("Fotograma %d descolocado; se resiembra.", objetivo)
            return self._leer(objetivo, True)

        self._pos_lectura = objetivo + 1
        self._guardar(objetivo, frame)
        return frame

    def _donde_dice_estar(self, esperado: int) -> bool:
        pos = int(self._cap.get(cv2.CAP_PROP_POS_FRAMES))
        if pos <= 0:
            return True
        return pos == esperado

    def _sembrar(self, desde: int, objetivo: int) -> bool:
        for intento in (desde, max(0, desde - 120), 0):
            self._cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, intento))
            real = int(self._cap.get(cv2.CAP_PROP_POS_FRAMES))
            if real < 0:
                real = max(0, intento)
            if real <= objetivo:
                self._pos_lectura = real
                return True
        self._pos_lectura = -1
        return False

    def _olvidar(self) -> None:
        self._cache.clear()
        self._cache_bytes = 0
        self._pos_lectura = 0


    def arrastrar(self, frame_idx: int) -> None:
        self._arrastre_destino = int(frame_idx)
        if not self._arrastre_timer.isActive():
            self._arrastre_timer.start(16)

    def _aplicar_arrastre(self) -> None:
        destino = self._arrastre_destino
        self._arrastre_destino = None
        if destino is not None:
            self._goto(destino)

    def step(self, delta: int) -> None:
        self.stop()
        self._goto(self._current_frame + delta)


    def toggle_play(self) -> None:
        if not self.is_loaded:
            return
        self._playing = not self._playing
        if self._playing:
            self._play_epoch = time.monotonic()
            self._play_start_frame = self._current_frame
            interval = int(1000 / (self._fps * self._speed))
            self._timer.start(max(16, interval))
            self._sync_audio_to_frame()
            self._media_player.play()
        else:
            self._timer.stop()
            self._media_player.pause()
        self.playback_toggled.emit(self._playing)

    def stop(self) -> None:
        if self._playing:
            self._playing = False
            self._timer.stop()
            self._media_player.pause()
            self.playback_toggled.emit(False)

    def set_speed(self, speed: float) -> None:
        self._speed = speed
        self._media_player.setPlaybackRate(speed)
        if self._playing:
            self._play_epoch = time.monotonic()
            self._play_start_frame = self._current_frame
            self._sync_audio_to_frame()
            self._timer.stop()
            interval = int(1000 / (self._fps * self._speed))
            self._timer.start(max(16, interval))

    def _advance(self) -> None:
        if self._cap is None or not self._playing:
            return
        if self._current_frame >= self._total_frames - 1:
            self.stop()
            return

        elapsed = time.monotonic() - self._play_epoch
        target = self._play_start_frame + int(elapsed * self._fps * self._speed)
        if target <= self._current_frame:
            return
        target = min(target, self._total_frames - 1)

        frame = self._leer(target)
        if frame is None:
            self.stop()
            return
        self._current_frame = target
        self._bgr = frame
        self.frame_changed.emit(self._current_frame)


    def mark_annotation_start(self) -> None:
        self.ann_start = self._current_frame

    def mark_annotation_end(self) -> None:
        self.ann_end = self._current_frame

    def clear_annotation_markers(self) -> None:
        self.ann_start = None
        self.ann_end = None

    def set_fight_start(self) -> None:
        self.fight_start = self._current_frame
        _log.debug("set_fight_start: fight_start=%s", self.fight_start)

    def set_fight_end(self) -> None:
        self.fight_end = self._current_frame
        _log.debug("set_fight_end: fight_end=%s", self.fight_end)


    def accumulate_wheel(self, delta_y: int, ctrl: bool, shift: bool) -> None:
        if ctrl and shift:
            multiplier = 60
        elif shift:
            multiplier = 30
        elif ctrl:
            multiplier = 10
        else:
            multiplier = 1
        self._wheel_accumulator += delta_y * multiplier
        self._wheel_timer.start(16)

    def _flush_wheel(self) -> None:
        if not self.is_loaded:
            self._wheel_accumulator = 0.0
            return

        acc = self._wheel_accumulator
        if acc == 0:
            return

        abs_acc = abs(acc)
        cfg = self._config
        if abs_acc >= cfg.wheel_threshold_large:
            step = cfg.wheel_step_large
        elif abs_acc >= cfg.wheel_threshold_medium:
            step = cfg.wheel_step_medium
        else:
            step = cfg.wheel_step_small

        dientes = int(abs_acc / 120)
        if dientes >= 1:
            gastado = dientes * 120
            self._wheel_accumulator = acc - (gastado if acc > 0 else -gastado)
        elif abs_acc >= self._RUIDO_RUEDA:
            dientes = 1
            self._wheel_accumulator = 0.0
        else:
            return

        total_steps = dientes * step
        self.step(total_steps if acc > 0 else -total_steps)


    def get_frames(self) -> list[np.ndarray]:
        if (
            not self.is_loaded
            or self.ann_start is None
            or self.ann_end is None
        ):
            return []

        a = min(self.ann_start, self.ann_end)
        b = max(self.ann_start, self.ann_end)
        frames: list[np.ndarray] = []
        for idx in range(a, b + 1):
            f = self._leer(idx)
            if f is None:
                break
            frames.append(f)
        return frames


    def fight_duration_s(self) -> Optional[float]:
        if self.fight_start is None or self.fight_end is None:
            return None
        return abs(self.fight_end - self.fight_start) / self._fps


    def _sync_audio_to_frame(self) -> None:
        if self._fps <= 0:
            return
        pos_ms = self._frame_to_position_ms(self._current_frame)
        self._media_player.setPosition(pos_ms)

    def _frame_to_position_ms(self, frame_idx: int) -> int:
        return int((frame_idx / self._fps) * 1000)

    def _on_media_error(self, error: QMediaPlayer.Error, error_string: str) -> None:
        _log.warning("QMediaPlayer error %s: %s", error, error_string)


    def set_volume(self, volume: float) -> None:
        self._volume = max(0.0, min(1.0, volume))
        self._audio_output.setVolume(self._volume)

    def volume(self) -> float:
        return self._volume

    def set_muted(self, muted: bool) -> None:
        self._audio_muted = muted
        self._audio_output.setMuted(muted)

    def is_muted(self) -> bool:
        return self._audio_muted
