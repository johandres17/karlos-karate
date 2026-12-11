from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass
from typing import Optional, Sequence

import cv2

_log = logging.getLogger(__name__)

PRESUPUESTO_S = 5.0
_CADA = 512
_COLA = 32
_FORMATO_CRUDO = -1


@dataclass(frozen=True)
class Frecuencia:
    medidos: int
    anunciados: int
    fps: float
    descolocados: int
    claves: int
    claves_descolocadas: int
    desvio_max_s: float
    completa: bool
    metodo: str

    @property
    def variable(self) -> bool:
        return self.descolocados > 0

    @property
    def salto_en_riesgo(self) -> bool:
        if self.claves_descolocadas > 0:
            return True
        return self.claves == 0 and self.descolocados > 0

    @property
    def proporcion(self) -> float:
        return self.descolocados / self.medidos if self.medidos else 0.0


def numero_por_tiempo(t_s: float, fps: float) -> int:
    return math.floor(fps * t_s + 0.5)


def analizar(tiempos_s: Sequence[float], claves: Sequence[bool], fps: float,
             anunciados: int = 0, completa: bool = True,
             metodo: str = "") -> Optional[Frecuencia]:
    if fps <= 0 or len(tiempos_s) < 2 or len(tiempos_s) != len(claves):
        return None
    pares = sorted(zip(tiempos_s, claves), key=lambda par: par[0])
    origen = pares[0][0]
    base = numero_por_tiempo(origen, fps)
    descolocados = 0
    n_claves = 0
    claves_descolocadas = 0
    desvio = 0.0
    for indice, (t, clave) in enumerate(pares):
        fuera = numero_por_tiempo(t, fps) - base != indice
        if fuera:
            descolocados += 1
        if clave:
            n_claves += 1
            if fuera:
                claves_descolocadas += 1
        desvio = max(desvio, abs((t - origen) - indice / fps))
    return Frecuencia(
        medidos=len(pares), anunciados=int(anunciados), fps=float(fps),
        descolocados=descolocados, claves=n_claves,
        claves_descolocadas=claves_descolocadas, desvio_max_s=desvio,
        completa=completa, metodo=metodo)


def _pasado(limite: Optional[float]) -> bool:
    return limite is not None and time.monotonic() > limite


def _leer(ruta: str, crudo: bool, limite: Optional[float]):
    cap = cv2.VideoCapture(ruta, cv2.CAP_FFMPEG)
    try:
        if not cap.isOpened():
            return None
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        anunciados = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if crudo and not cap.set(cv2.CAP_PROP_FORMAT, _FORMATO_CRUDO):
            return None
        tiempos: list[float] = []
        claves: list[bool] = []
        completa = True
        while cap.grab():
            tiempos.append(cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0)
            if crudo:
                claves.append(cap.get(cv2.CAP_PROP_LRF_HAS_KEY_FRAME) > 0)
            else:
                claves.append(int(cap.get(cv2.CAP_PROP_FRAME_TYPE)) == ord("I"))
            if len(tiempos) % _CADA == 0 and _pasado(limite):
                completa = False
                break
        return tiempos, claves, fps, anunciados, completa
    finally:
        cap.release()


def _con_tiempos(tiempos: Sequence[float]) -> bool:
    return len(tiempos) >= 2 and sum(1 for t in tiempos if t == 0.0) <= 1


def _fiable(tiempos: Sequence[float], anunciados: int, completa: bool) -> bool:
    if not _con_tiempos(tiempos):
        return False
    if completa and anunciados > 0:
        margen = max(8, int(0.02 * anunciados))
        if abs(len(tiempos) - anunciados) > margen:
            return False
    return True


def medir_decodificando(ruta: str) -> Optional[Frecuencia]:
    leido = _leer(ruta, False, None)
    if leido is None or not _con_tiempos(leido[0]):
        return None
    tiempos, claves, fps, anunciados, completa = leido
    return analizar(tiempos, claves, fps, anunciados, completa, "decoding")


def medir(ruta: str, presupuesto_s: Optional[float] = None) -> Optional[Frecuencia]:
    limite = None if presupuesto_s is None else time.monotonic() + presupuesto_s
    try:
        leido = _leer(ruta, True, limite)
        metodo = "packets"
        if leido is None or not _fiable(leido[0], leido[3], leido[4]):
            if _pasado(limite):
                return None
            leido = _leer(ruta, False, limite)
            metodo = "decoding"
            if leido is not None and not _con_tiempos(leido[0]):
                return None
        if leido is None:
            return None
        tiempos, claves, fps, anunciados, completa = leido
        if metodo == "packets" and not completa:
            orden = sorted(zip(tiempos, claves), key=lambda par: par[0])[:-_COLA]
            tiempos = [t for t, _ in orden]
            claves = [c for _, c in orden]
        return analizar(tiempos, claves, fps, anunciados, completa, metodo)
    except Exception:
        _log.exception("No se pudieron medir los tiempos de %s", ruta)
        return None
