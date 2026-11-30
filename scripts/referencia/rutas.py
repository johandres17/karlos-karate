from __future__ import annotations

import importlib
from types import ModuleType


def modulo(nuevo: str, viejo: str) -> ModuleType:
    try:
        return importlib.import_module(nuevo)
    except ModuleNotFoundError as exc:
        if exc.name not in (nuevo, nuevo.split(".")[0]):
            raise
        return importlib.import_module(viejo)


def poner_la_edicion() -> None:
    try:
        from karlos_ediciones import karate
    except ModuleNotFoundError as exc:
        if exc.name not in ("karlos_ediciones", "karlos_ediciones.karate"):
            raise
        return
    karate.poner_en_marcha()
