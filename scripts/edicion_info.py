from __future__ import annotations

import importlib
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))


def info(edicion: str = "karlos", sistema: str = "windows") -> dict[str, str]:
    e = importlib.import_module(f"karlos_ediciones.{edicion}").EDICION
    return {"edicion": edicion, "nombre": e.nombre, "version": e.version,
            "zip": f"{e.nombre.replace(' ', '')}-{sistema.capitalize()}-v{e.version}.zip",
            "spec": f"karlos_{sistema}.spec"}


if __name__ == "__main__":
    edicion = (sys.argv[1] if len(sys.argv) > 1 else "").strip() or "karlos"
    sistema = (sys.argv[2] if len(sys.argv) > 2 else "windows").strip()
    for clave, valor in info(edicion, sistema).items():
        print(f"{clave}={valor}")
