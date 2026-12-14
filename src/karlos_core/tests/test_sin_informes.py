from __future__ import annotations

import ast
import importlib.util
import json
from pathlib import Path

import pytest
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QAbstractButton, QApplication

from karlos_core import catalogo
from karlos_core.controllers.annotation_controller import AnnotationController
from karlos_core.models.annotation import Annotation
from karlos_core.models.state import FightSession
from karlos_core.utils.config_loader import load_config
from karlos_core.utils.i18n import I18n
from karlos_libre import protocolo
from karlos_libre.studio import STUDIO
from karlos_salidas.salidas import SALIDAS

SRC = Path(__file__).resolve().parents[2]
RETIRADAS = json.loads((Path(__file__).parent / 'datos' / 'textos_informes_retirados.json').read_text(encoding='utf-8'))
METODOS = ('informe_pdf', 'informe_entrenador', 'vista_informe')
DEPORTES = ('karate', 'taekwondo', 'box', 'kickboxing', 'custom')


def test_el_paquete_no_contiene_los_modulos_retirados():
    for nombre in ('pdf_report_generator', 'relatorio_treinador', 'match_report', 'metricas_combate'):
        assert not (SRC / 'karlos_salidas' / f'{nombre}.py').exists()
        assert importlib.util.find_spec(f'karlos_salidas.{nombre}') is None
    assert importlib.util.find_spec('karlos_taekwondo.informe_pdf') is None


def test_ningun_modulo_importa_reportlab():
    for ruta in SRC.rglob('*.py'):
        for nodo in ast.walk(ast.parse(ruta.read_text(encoding='utf-8'))):
            if isinstance(nodo, ast.Import):
                assert not any(n.name.split('.')[0] == 'reportlab' for n in nodo.names)
            elif isinstance(nodo, ast.ImportFrom):
                assert (nodo.module or '').split('.')[0] != 'reportlab'
            elif isinstance(nodo, ast.Call) and nodo.args:
                funcion = nodo.func
                nombre = funcion.id if isinstance(funcion, ast.Name) else getattr(funcion, 'attr', '')
                argumento = nodo.args[0]
                if nombre in ('__import__', 'import_module') and isinstance(argumento, ast.Constant):
                    assert not str(argumento.value).startswith('reportlab')


@pytest.mark.parametrize('deporte', DEPORTES)
@pytest.mark.parametrize('idioma', tuple(I18n.LANGS))
def test_las_salidas_y_la_ventana_no_ofrecen_informes(deporte, idioma):
    estado = catalogo.CATALOGO.estado()
    traductor = I18n()
    anterior = traductor.lang
    controlador = None
    menus = []
    try:
        if deporte == 'custom':
            STUDIO.activar(protocolo.ejemplo())
        paquete = catalogo.establecer(deporte)
        for salidas in (SALIDAS, paquete.salidas()):
            assert all(not hasattr(salidas, nombre) for nombre in METODOS)
        for clave in RETIRADAS:
            assert clave not in I18n._STRINGS
            assert clave not in paquete.textos()
        traductor.set_lang(idioma)
        configuracion, metadatos = load_config(deporte)
        controlador = AnnotationController(configuracion, metadatos)
        controlador.aplicar_modo_inicial()
        ventana = controlador.window
        assert ventana._stack.count() == 2
        assert not hasattr(ventana, 'match_report')
        prohibidos = {texto for textos in RETIRADAS.values() for texto in textos.values()} | set(RETIRADAS)
        anotacion = Annotation(athlete='AKA', category='ATTACK', subcategory='', technique='')
        for modo in (False, True):
            ventana.aplicar_modo(modo)
            for anotaciones in ([], [anotacion]):
                ventana.project_hub.set_sessions([FightSession(id=1, video_path='', annotations=anotaciones)])
                menu, acciones = ventana.project_hub._construir_menu(0)
                menus.append(menu)
                elementos = [*ventana.findChildren(QAbstractButton), *ventana.findChildren(QAction)]
                for elemento in elementos:
                    assert elemento.text().strip() not in prohibidos
                    assert elemento.toolTip().strip() not in prohibidos
                botones = ventana.project_hub._table.cellWidget(0, ventana.project_hub.COL_ACTIONS).findChildren(QAbstractButton)
                assert len(botones) == 1 and botones[0].isEnabled()
                assert ventana.project_hub.session_double_clicked in acciones.values()
                separador = True
                for accion in menu.actions():
                    assert not (separador and accion.isSeparator())
                    separador = accion.isSeparator()
                assert not separador
    finally:
        if controlador is not None:
            controlador.window.close()
        for menu in menus:
            menu.deleteLater()
        catalogo.CATALOGO.reponer(estado)
        traductor.set_lang(anterior)
        QApplication.processEvents()
