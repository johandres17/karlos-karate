from __future__ import annotations

import os
from typing import Optional

CLAVE = "project_hub/recent_folders"
EXTENSIONES_DE_VIDEO = (".mp4", ".avi", ".mov", ".mkv")


def recientes(ajustes) -> list[str]:
    valor = ajustes.value(CLAVE, []) or []
    if isinstance(valor, str):
        valor = [valor]
    return [str(c) for c in valor if c]


def carpeta_de_arranque(ajustes) -> Optional[str]:
    for carpeta in recientes(ajustes):
        if os.path.isdir(carpeta) and _tiene_videos(carpeta):
            return carpeta
    return None


def _tiene_videos(carpeta: str) -> bool:
    try:
        nombres = os.listdir(carpeta)
    except OSError:
        return False
    return any(n.lower().endswith(EXTENSIONES_DE_VIDEO)
               and os.path.isfile(os.path.join(carpeta, n)) for n in nombres)
