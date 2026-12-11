from __future__ import annotations

import ast
import re
from pathlib import Path

from karlos_core.utils.i18n import I18n

SRC = Path(__file__).resolve().parents[2]
PAQUETES = ("karlos_core", "karlos_taekwondo", "karlos_boxing", "karlos_kickboxing",
            "karlos_libre", "karlos_ediciones")
DOCUMENTOS = {"i18n.py", "textos.py"}
IDIOMAS = {"es", "en", "fr", "pt", "it", "ja"}

UI = {
    "about", "set_status_message", "setText",
    "setToolTip", "setWindowTitle", "setPlaceholderText", "QLabel", "QPushButton", "QToolButton",
    "addItem", "addItems", "addAction", "QAction", "setTitle", "addTab", "setStatusTip", "showMessage",
    "set_pending_text", "setInformativeText", "addButton", "addRow", "insertRow", "_add_combo",
    "_add_field", "_add_section_header", "boton", "campo", "seccion", "opcion", "etiqueta",
    "QCheckBox", "QRadioButton", "QGroupBox", "setHeaderLabels", "setHorizontalHeaderLabels",
    "addMenu", "QMenu", "setLabelText", "getOpenFileName", "getSaveFileName", "getExistingDirectory",
    "getText", "getItem", "setDetailedText", "_fila", "_stat_row", "set_state", "set_status_state",
    "mostrar_espera", "mostrar_paso", "setWhatsThis", "QTableWidgetItem", "set_pass_label",
    "_add_row", "setTabText", "setItemText", "insertItem", "QMessageBox",
}
CAJAS = {"information", "warning", "critical", "question"}
PALABRA = re.compile(r"[A-Za-zÀ-ÿ]{3,}")
MARCADOR = re.compile(r"\{(\w*)\}")

PERMITIDOS = {
    "AKA",
    "CSV (*.csv)",
    "F:{…}/{…}  {…}s  {…}FPS",
    "KARLOS <span style='color:{…}'>{…}</span>",
    "<span style='color:{…};font-weight:600'>{…}</span><span style='color:{…}'>&nbsp;–&nbsp;</span>"
    "<span style='color:{…};font-weight:600'>{…}</span>",
    "Studio",
    "{…} · Studio",
}


def _texto(nodo):
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
        return nodo.value
    if isinstance(nodo, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) and isinstance(v.value, str) else "{…}"
                       for v in nodo.values)
    if isinstance(nodo, ast.BinOp) and isinstance(nodo.op, ast.Add):
        a, b = _texto(nodo.left), _texto(nodo.right)
        if a is not None or b is not None:
            return (a or "{…}") + (b or "{…}")
    return None


def _parece_texto(s):
    if not s or not PALABRA.search(s):
        return False
    limpio = s.replace("{…}", "").strip()
    if not limpio or re.fullmatch(r"[a-z0-9_.\-/:]+", limpio):
        return False
    if re.fullmatch(r"(ph|fa5s|fa|mdi)\.[a-z0-9\-]+", limpio):
        return False
    if ";" in limpio and ":" in limpio and "px" in limpio:
        return False
    return not limpio.startswith(("#", "QPushButton", "QLabel", "QWidget", "background", "color:", "border"))


def _es_de_interfaz(func):
    if isinstance(func, ast.Attribute):
        if func.attr in CAJAS:
            return isinstance(func.value, ast.Name) and func.value.id == "QMessageBox"
        return func.attr in UI
    return isinstance(func, ast.Name) and func.id in UI


def _textos_fijos():
    halla = []
    for paquete in PAQUETES:
        for ruta in sorted((SRC / paquete).rglob("*.py")):
            rel = ruta.relative_to(SRC)
            if "tests" in rel.parts or rel.name in DOCUMENTOS:
                continue
            for nodo in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
                if not isinstance(nodo, ast.Call) or not _es_de_interfaz(nodo.func):
                    continue
                for arg in list(nodo.args) + [k.value for k in nodo.keywords]:
                    for c in (arg.elts if isinstance(arg, (ast.List, ast.Tuple)) else [arg]):
                        s = _texto(c)
                        if s is not None and _parece_texto(s) and s not in PERMITIDOS:
                            halla.append(f"{rel}:{c.lineno} {s!r}")
    return halla


def test_ningun_texto_de_interfaz_queda_escrito_a_mano():
    assert _textos_fijos() == []


def _entradas():
    from karlos_core import catalogo
    yield from (("núcleo", clave, entrada) for clave, entrada in I18n._STRINGS.items())
    for deporte in catalogo.registrados():
        for clave, entrada in catalogo.paquete(deporte).textos().items():
            yield deporte, clave, entrada


def test_cada_clave_esta_en_seis_idiomas_con_los_mismos_marcadores():
    mal = []
    for origen, clave, entrada in _entradas():
        marcadores = {tuple(sorted(MARCADOR.findall(texto))) for texto in entrada.values()}
        if set(entrada) != IDIOMAS or len(marcadores) != 1 or not all(t.strip() for t in entrada.values()):
            mal.append(f"{origen}: {clave}")
    assert mal == []


def test_round_titulo_sin_adorno():
    assert all("✦" not in texto for texto in I18n._STRINGS["round.titulo"].values())
