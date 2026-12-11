import os
import sys
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QApplication

from karlos_core.utils.app_logging import get_logger, setup_logging
from karlos_core.utils.config_loader import load_config
from karlos_core.views.theme import Palette, build_global_qss, configurar_fuente


def diagnostico() -> int:
    from karlos_core import identidad
    fallos = []
    lineas = [f"{identidad.en_marcha().nombre.upper()} — diagnostics", ""]

    def decir(texto):
        lineas.append(texto)
        try:
            print(texto)
        except OSError:
            pass

    def probar(nombre, funcion):
        try:
            bien, detalle = funcion()
        except Exception as exc:
            bien, detalle = False, str(exc)[:90]
        decir(f"  {'OK  ' if bien else 'FAIL'}  {nombre}"
              + (f"  — {detalle}" if detalle else ""))
        if not bien:
            fallos.append(nombre)

    def leer_video():
        import cv2
        import numpy as np
        import tempfile
        from pathlib import Path as _P
        d = _P(tempfile.mkdtemp()) / "v.mp4"
        w = cv2.VideoWriter(str(d), cv2.VideoWriter_fourcc(*"mp4v"), 10.0,
                            (64, 48))
        for i in range(5):
            w.write(np.full((48, 64, 3), i * 20, dtype=np.uint8))
        w.release()
        cap = cv2.VideoCapture(str(d))
        ok_, _f = cap.read()
        cap.release()
        return ok_, "writes and reads video"

    probar("OpenCV", leer_video)

    def lectores():
        import cv2 as _cv
        reg = _cv.videoio_registry
        nombres = sorted({reg.getBackendName(b) for b in reg.getBackends()})
        ffmpeg = bool(reg.hasBackend(_cv.CAP_FFMPEG))
        return ffmpeg, ("FFMPEG " + ("present" if ffmpeg else "MISSING")
                        + "; backends: " + ", ".join(nombres))

    probar("video backends", lectores)


    def video_real():
        ruta = os.environ.get("KARLOS_DIAG_VIDEO")
        if not ruta:
            return True, "no external video (skipped)"
        import cv2 as _cv
        cap = _cv.VideoCapture(ruta)
        abierto = cap.isOpened()
        lector = cap.getBackendName() if abierto else "none"
        n = int(cap.get(_cv.CAP_PROP_FRAME_COUNT)) if abierto else 0
        ok_, frame = cap.read() if abierto else (False, None)
        cap.release()
        return bool(ok_ and frame is not None), (
            f"{'opens' if abierto else 'does NOT open'} with {lector}, {n} frames, "
            f"first frame {'read' if ok_ else 'NOT read'}")

    probar("external video", video_real)

    def fotograma_exacto():
        ruta = os.environ.get("KARLOS_DIAG_VIDEO")
        if not ruta:
            return True, "no external video (skipped)"
        import cv2 as _cv
        cap = _cv.VideoCapture(ruta)
        if not cap.isOpened():
            return False, "does not open"
        total = int(cap.get(_cv.CAP_PROP_FRAME_COUNT))
        puntos = [p for p in (100, total // 3, total // 2, total - 200)
                  if 0 < p < total]
        fallos = []
        for pedido in puntos:
            cap.set(_cv.CAP_PROP_POS_FRAMES, pedido)
            quedo = int(cap.get(_cv.CAP_PROP_POS_FRAMES))
            ok_, _f = cap.read()
            if not ok_ or quedo != pedido:
                fallos.append(f"{pedido}→{quedo}")
        cap.release()
        return not fallos, (f"{len(puntos)} exact seeks"
                            if not fallos
                            else "does NOT land on the requested frame: " + ", ".join(fallos))

    probar("exact frame", fotograma_exacto)

    def tiempos_de_los_fotogramas():
        ruta = os.environ.get("KARLOS_DIAG_VIDEO")
        if not ruta:
            return True, "no external video (skipped)"
        from karlos_core.utils import frecuencia
        medida = frecuencia.medir(ruta)
        if medida is None:
            return False, "the frame times could not be read"
        if not medida.variable:
            return True, f"constant frame rate, {medida.medidos} frames measured"
        return False, (
            f"VARIABLE frame rate: {medida.descolocados} of {medida.medidos} frames are not at "
            f"the time of their number (largest difference {medida.desvio_max_s:.3f} s; "
            f"key frames affected: {medida.claves_descolocadas} of {medida.claves})")

    probar("frame timing", tiempos_de_los_fotogramas)


    def reglas():
        from karlos_core.models import regras
        return regras.ESQUIVA_JANELA_S > 0, (
            f"dodge ≤{regras.ESQUIVA_JANELA_S:.0f}s · does not group actions "
            f"· does not reject short feints")

    probar("codebook", reglas)


    def hojas():
        import openpyxl
        return True, "openpyxl present"

    probar("xlsx export", hojas)

    def interfaz():
        from PySide6.QtWidgets import QApplication
        from karlos_core import catalogo
        from karlos_core.utils.config_loader import load_config
        from karlos_core.views.main_window import MainWindow
        QApplication.instance() or QApplication([])
        cfg, meta = load_config(catalogo.activo().id)
        w = MainWindow(cfg, meta)
        return w.project_hub is not None, "the window is built"

    probar("interface", interfaz)

    decir(f"\n{'All checks passed.' if not fallos else 'FAILED: ' + ', '.join(fallos)}")
    destino = os.environ.get("KARLOS_DIAG_FILE")
    if destino:
        from pathlib import Path as _P
        _P(destino).write_text("\n".join(lineas), encoding="utf-8")
    return 1 if fallos else 0


_anotador: list = []


def abrir_anotador(deporte: str):
    from karlos_core import catalogo
    from karlos_core.controllers.annotation_controller import AnnotationController
    catalogo.establecer(deporte)
    config, sport_meta = load_config(deporte)
    controller = AnnotationController(config, sport_meta)
    controller.al_cambiar_de_deporte = (
        lambda nuevo, anterior=controller: cambiar_de_deporte(anterior, nuevo))
    _anotador[:] = [controller]
    controller.aplicar_modo_inicial()
    controller.show()
    return controller


def cambiar_de_deporte(anterior, deporte):
    if not anterior.cerrar():
        return None
    return abrir_anotador(deporte() if callable(deporte) else deporte)


def main() -> None:
    from karlos_core import identidad
    try:
        edicion = identidad.en_marcha()
    except LookupError:
        sys.stderr.write("Karlos se arranca desde una edición: "
                         "python -m karlos_ediciones.karlos\n")
        sys.exit(2)
    setup_logging()
    log = get_logger(__name__)
    try:
        from karlos_core._build_info import BUILD_COMMIT, BUILD_TIMESTAMP
    except ImportError:
        BUILD_COMMIT = BUILD_TIMESTAMP = "unknown"
    log.info(
        "%s v%s starting (build %s, %s)",
        edicion.nombre.upper(), edicion.version, BUILD_COMMIT, BUILD_TIMESTAMP,
    )

    if os.environ.get("KARLOS_SMOKE_TEST") == "1":
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from karlos_core.controllers.annotation_controller import (
            AnnotationController,
        )
        log.info("SMOKE OK: full import chain loads")
        print("SMOKE OK")
        return

    if "--diagnostico" in sys.argv:
        sys.exit(diagnostico())

    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setApplicationName(edicion.nombre)
    app.setApplicationVersion(edicion.version)
    configurar_fuente(app)

    app.setStyleSheet(build_global_qss(Palette()))

    from karlos_core.views.dialogo_deporte import elegir_inicio
    elegido = elegir_inicio()
    if elegido is None:
        sys.exit(0)
    abrir_anotador(elegido[0])

    sys.exit(app.exec())


if __name__ == "__main__":
    main()