from __future__ import annotations

import ast
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from karlos_core import catalogo

SRC = Path(__file__).resolve().parents[2]
PAQUETES = ("karlos_core", "karlos_salidas", "karlos_taekwondo", "karlos_boxing",
            "karlos_kickboxing", "karlos_libre")
DEPORTES = ("karate", "taekwondo", "box", "boxing", "kickboxing")
LISTA_BLANCA: set[tuple[str, int, str]] = set()


def _archivos(paquete):
    return sorted(ruta for ruta in (SRC / paquete).rglob("*.py")
                  if "tests" not in ruta.relative_to(SRC).parts)


def _importaciones(ruta):
    partes = ruta.relative_to(SRC).with_suffix("").parts
    paquete = partes[:-1]
    for nodo in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
        if isinstance(nodo, ast.Import):
            yield from (nombre.name for nombre in nodo.names)
        elif isinstance(nodo, ast.ImportFrom):
            base = nodo.module or ""
            if nodo.level:
                base = ".".join((*paquete[:len(paquete) - nodo.level + 1],
                                 *([base] if base else [])))
            yield base
            yield from (f"{base}.{nombre.name}" for nombre in nodo.names)


@pytest.mark.parametrize("paquete", PAQUETES)
def test_ningun_paquete_importa_del_karate(paquete):
    malas = [(str(ruta.relative_to(SRC)), modulo)
             for ruta in _archivos(paquete) for modulo in _importaciones(ruta)
             if modulo.split(".")[0] == "karlos_karate"]
    assert not malas


def test_el_nucleo_no_importa_deportes_ni_salidas():
    prohibidos = {*PAQUETES[1:], "karlos_karate"}
    malas = [(str(ruta.relative_to(SRC)), modulo)
             for ruta in _archivos("karlos_core") for modulo in _importaciones(ruta)
             if modulo.split(".")[0] in prohibidos]
    assert not malas


def test_las_salidas_solo_dependen_del_nucleo_y_de_bibliotecas():
    malas = [(str(ruta.relative_to(SRC)), modulo)
             for ruta in _archivos("karlos_salidas") for modulo in _importaciones(ruta)
             if modulo.split(".")[0].startswith("karlos_")
             and modulo.split(".")[0] not in ("karlos_core", "karlos_salidas")]
    assert not malas


def test_el_nucleo_no_nombra_deportes():
    apariciones = set()
    patron = re.compile(r"\b(?:Tsuki|Kizami|Gyaku|WKF)\b")
    for ruta in _archivos("karlos_core"):
        relativa = ruta.relative_to(SRC).as_posix()
        if relativa == "karlos_core/utils/i18n.py":
            continue
        texto = ruta.read_text(encoding="utf-8")
        for nodo in ast.walk(ast.parse(texto)):
            if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str) and nodo.value in DEPORTES:
                apariciones.add((relativa, nodo.lineno, nodo.value))
        for numero, linea in enumerate(texto.splitlines(), 1):
            apariciones.update((relativa, numero, coincidencia.group())
                               for coincidencia in patron.finditer(linea))
    assert apariciones == LISTA_BLANCA


def test_las_salidas_no_escriben_terminos_de_karate():
    apariciones = []
    patron = re.compile(r"\b(?:AKA|AO|Tatami|Dojo|Jodan|Chudan|Gedan|IPPON|Ippon|WAZA|Waza|YUKO|Yuko|SENSHU|Senshu|"
                        r"CHUI|Chui|HANSOKU|Hansoku|SHIKKAKU|Shikkaku|Atoshibaraku|Kumite|Kata|Tsuki|Kizami|Gyaku|"
                        r"Geri|WKF)\b|Minute_")
    for ruta in _archivos("karlos_salidas"):
        relativa = ruta.relative_to(SRC).as_posix()
        texto = ruta.read_text(encoding="utf-8")
        for nodo in ast.walk(ast.parse(texto)):
            if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
                if nodo.value in DEPORTES or patron.search(nodo.value):
                    apariciones.append((relativa, nodo.lineno, nodo.value))
    assert apariciones == []


@pytest.fixture
def activar_deporte():
    estado = catalogo.CATALOGO.estado()

    def activar(deporte):
        if deporte == "custom":
            from karlos_libre import protocolo
            from karlos_libre.studio import STUDIO
            STUDIO.activar(protocolo.ejemplo())
        return catalogo.establecer(deporte)

    yield activar
    catalogo.CATALOGO.reponer(estado)


@pytest.mark.parametrize("deporte", ["karate", "taekwondo", "box", "kickboxing", "custom"])
def test_los_constructores_resuelven_el_deporte_activo(deporte, activar_deporte):
    from karlos_core.controllers.annotation_flow_controller import AnnotationFlowController
    from karlos_core.models.annotation import Annotation
    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.bout_info_popup import BoutInfoPopup
    from karlos_core.views.edit_annotation_popup import EditAnnotationPopup

    activar_deporte(deporte)
    configuracion, _ = load_config(deporte)
    anotacion = Annotation(athlete="AKA", category="", subcategory="", technique="")
    edicion = EditAnnotationPopup(anotacion, configuracion, configuracion.colors)
    combate = BoutInfoPopup()
    flujo = AnnotationFlowController(*([MagicMock()] * 9), video_path_callback=lambda: "")
    assert edicion._sport_id == combate._sport_id == flujo._sport_id == deporte


@pytest.mark.parametrize("deporte", ["karate", "taekwondo", "box", "kickboxing", "custom"])
def test_el_panel_de_faltas_lo_declara_el_paquete(deporte, activar_deporte):
    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.annotation_panel import AnnotationPanelView

    paquete = activar_deporte(deporte)
    configuracion, _ = load_config(deporte)
    panel = AnnotationPanelView(configuracion, deporte)
    assert (panel._grp_faltas is not None) == (deporte == "karate")
    assert paquete.configuracion().get("panel_de_faltas", False) == (deporte == "karate")


@pytest.mark.parametrize("deporte", ["karate", "taekwondo", "box", "kickboxing", "custom"])
def test_el_gancho_de_accion_conserva_la_cancelacion_y_el_mensaje(deporte, activar_deporte):
    from karlos_core.controllers.annotation_flow_controller import AnnotationFlowController
    from karlos_core.utils.i18n import I18n

    activar_deporte(deporte)
    ventana = MagicMock()
    controlador = SimpleNamespace(_tv=SimpleNamespace(records=[]),
                                 _ap=SimpleNamespace(athlete="AKA"), _win=ventana)
    estado = MagicMock()
    video = MagicMock(ann_start=10, ann_end=20)
    permitido = AnnotationFlowController._cumple_reglas(controlador, estado, video, "Tsuki", "", "")
    assert permitido == (deporte != "karate")
    if deporte == "karate":
        estado.reset.assert_called_once_with()
        video.clear_annotation_markers.assert_called_once_with()
        ventana.set_pending_text.assert_called_once_with("")
        ventana.set_status_message.assert_called_once_with(I18n().t("pro.tsuki_sin_guardia"))
    else:
        estado.reset.assert_not_called()
        video.clear_annotation_markers.assert_not_called()
        ventana.set_status_message.assert_not_called()
    assert AnnotationFlowController._cumple_reglas(controlador, estado, video, "Tsuki", "", "Lead")
    assert AnnotationFlowController._cumple_reglas(controlador, estado, video, "Feint", "", "")
