from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

from karlos_core.catalogo import CATALOGO, Catalogo
from karlos_core.deporte import SportPack

_log = logging.getLogger(__name__)

CARPETA_POR_DEFECTO = Path.home() / ".karlos"


@dataclass(frozen=True)
class Edicion:
    nombre: str
    version: str
    identificador: str
    ajustes: tuple[str, str]
    carpeta: Path
    deportes: tuple[tuple[str, Callable[[], SportPack]], ...]
    descriptor: str = ""
    ajustes_anteriores: Optional[tuple[str, str]] = None
    carpeta_anterior: Optional[Path] = None
    studio: Any = None
    programas_de_un_deporte: tuple[tuple[str, str], ...] = ()

    def registrar_en(self, catalogo: Catalogo) -> None:
        for id, fabrica in self.deportes:
            catalogo.registrar(id, fabrica)


_en_marcha: Optional[Edicion] = None


def poner_en_marcha(edicion: Edicion) -> None:
    global _en_marcha
    if _en_marcha is edicion:
        return
    if _en_marcha is not None:
        raise RuntimeError(f"ya está en marcha {_en_marcha.nombre}: un programa es una sola edición")
    edicion.registrar_en(CATALOGO)
    _repartir_carpeta(edicion.carpeta)
    heredar(edicion)
    _en_marcha = edicion


def _repartir_carpeta(carpeta: Path) -> None:
    from karlos_core.controllers.session_manager import SessionManager
    from karlos_core.utils import app_logging
    app_logging.LOG_DIR = carpeta / "logs"
    app_logging.LOG_FILE = carpeta / "logs" / "karlos.log"
    SessionManager._GLOBAL_ROUNDS_DIR = carpeta
    SessionManager._GLOBAL_ROUNDS_PATH = carpeta / "rounds.json"


def heredar(edicion: Edicion) -> None:
    if edicion.ajustes_anteriores:
        from PySide6.QtCore import QSettings
        nuevos = QSettings(*edicion.ajustes)
        if not nuevos.allKeys():
            viejos = QSettings(*edicion.ajustes_anteriores)
            for clave in viejos.allKeys():
                nuevos.setValue(clave, viejos.value(clave))
            nuevos.sync()
    if edicion.carpeta_anterior:
        import shutil
        viejo = edicion.carpeta_anterior / "rounds.json"
        nuevo = edicion.carpeta / "rounds.json"
        if viejo.is_file() and not nuevo.exists():
            nuevo.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(viejo, nuevo)


def programa() -> str:
    e = _en_marcha
    return f"{e.nombre} {e.version}" if e is not None else "Karlos"


def titulo() -> str:
    e = en_marcha()
    if len(e.deportes) > 1:
        return f"{e.nombre} {CATALOGO.activo().nombre}"
    return e.nombre


def en_marcha() -> Edicion:
    if _en_marcha is None:
        raise LookupError("no hay ninguna edición en marcha: el lanzador, la suite o el script "
                          "tiene que poner una (karlos_ediciones)")
    return _en_marcha


def ajustes():
    from PySide6.QtCore import QSettings
    return QSettings(*en_marcha().ajustes)
