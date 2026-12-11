from __future__ import annotations

import json
import os
import shutil
import uuid
from pathlib import Path
from typing import Iterable, Optional

from karlos_libre import protocolo as pr

USADA = ".used"
PAPELERA = "deleted"
MAX_BYTES = 1 << 20


def carpeta() -> Path:
    from karlos_core import identidad
    destino = identidad.en_marcha().carpeta / "protocols"
    destino.mkdir(parents=True, exist_ok=True)
    return destino


def _base(p: dict) -> str:
    return f"{p['id']}-v{int(p['version'])}"


def _nombre_de_archivo(p: dict) -> str:
    return f"{_base(p)}.json"


def _escribir(ruta: Path, texto: str) -> None:
    temporal = ruta.with_name(f".{ruta.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporal.write_text(texto, encoding="utf-8")
        os.replace(temporal, ruta)
    finally:
        temporal.unlink(missing_ok=True)


def _id_en(ruta: Path) -> Optional[str]:
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    return datos.get("id") if isinstance(datos, dict) else None


def _instalar(p: dict) -> None:
    ruta = _ruta_de(p)
    if ruta.exists() and _id_en(ruta) != p["id"]:
        raise ValueError(f"{ruta.name} holds another protocol")
    _escribir(ruta, pr.a_json(p))


def leer(ruta: Path) -> dict:
    return pr.de_json(Path(ruta).read_text(encoding="utf-8"))


def _todos(donde: Optional[Path] = None) -> list[tuple[Path, dict]]:
    salida = []
    for ruta in sorted((donde or carpeta()).glob("*.json")):
        if ruta.name.startswith("."):
            continue
        try:
            if ruta.stat().st_size > MAX_BYTES:
                continue
            salida.append((ruta, leer(ruta)))
        except (OSError, ValueError, RecursionError):
            continue
    return salida


def versiones(protocolo_id: str) -> list[dict]:
    return sorted((p for _r, p in _todos() if p["id"] == protocolo_id),
                  key=lambda p: p["version"])


def listar() -> list[dict]:
    ultimos: dict[str, dict] = {}
    for _ruta, p in _todos():
        if p["id"] not in ultimos or p["version"] > ultimos[p["id"]]["version"]:
            ultimos[p["id"]] = p
    return sorted(ultimos.values(), key=lambda p: (p["name"].casefold(), p["id"]))


def _marca(p: dict) -> Path:
    return carpeta() / f"{_base(p)}{USADA}"


def esta_usado(p: dict) -> bool:
    return bool(p.get("id")) and _marca(p).exists()


def marcar_usado(p: dict) -> None:
    if not p.get("id"):
        return
    try:
        _marca(p).touch(exist_ok=True)
    except OSError:
        from karlos_core.utils.app_logging import get_logger
        get_logger(__name__).warning("Could not mark %s as used", _base(p), exc_info=True)


def cargada(p: dict) -> bool:
    from karlos_core import catalogo
    from karlos_core.deporte import protocolo_de
    if not p.get("id") or pr.ID_DEPORTE not in catalogo.registrados():
        return False
    activo = protocolo_de(catalogo.paquete(pr.ID_DEPORTE)) or {}
    return activo.get("id") == p["id"] and activo.get("version") == p.get("version")


def protegida(p: dict) -> bool:
    return esta_usado(p) or cargada(p)


def _ruta_de(p: dict) -> Path:
    return carpeta() / _nombre_de_archivo(p)


def guardar(entrada: dict) -> dict:
    p = pr.fijar_ids(entrada)
    if pr.validar(p, definitivo=True):
        raise ValueError("the protocol is not valid")
    anteriores = versiones(p["id"])
    if anteriores:
        ultima = anteriores[-1]
        misma = next((v for v in anteriores if v["version"] == p["version"]), None)
        if misma is not None and pr.huella(misma) == pr.huella(p) and misma["name"] == p["name"]:
            return misma
        if misma is None or protegida(misma) or p["version"] < ultima["version"]:
            p["version"] = ultima["version"] + 1
    p = pr.con_huella(p)
    _instalar(p)
    return p


def duplicar(entrada: dict, nombre: str) -> dict:
    p = pr.normalizar(entrada)
    p.pop("fingerprint", None)
    p["id"] = ""
    p["name"] = nombre
    p["version"] = 1
    return guardar(p)


def borrar(protocolo_id: str) -> int:
    papelera = carpeta() / PAPELERA
    movidos = 0
    for ruta, p in _todos():
        if p["id"] == protocolo_id:
            papelera.mkdir(exist_ok=True)
            destino = papelera / ruta.name
            n = 2
            while destino.exists():
                destino = papelera / f"{ruta.stem}.{n}{ruta.suffix}"
                n += 1
            shutil.move(str(ruta), str(destino))
            movidos += 1
    return movidos


def importar(ruta: Path) -> dict:
    p = leer(Path(ruta))
    instalados = [q for _r, q in _todos()]
    existente = next((q for q in instalados
                      if q["id"] == p["id"] and q["fingerprint"] == p["fingerprint"]), None)
    if existente is not None:
        return existente
    conocidas = instalados + [q for _r, q in _todos(carpeta() / PAPELERA)]
    mismas = [q for q in conocidas if q["id"] == p["id"] and q["version"] == p["version"]]
    choca = any(q["fingerprint"] != p["fingerprint"] for q in mismas)
    if choca or (esta_usado(p) and not mismas):
        p = dict(p, id="")
        p = pr.fijar_ids(p)
    p = pr.con_huella(p)
    _instalar(p)
    return p


def exportar(p: dict, destino: Path) -> Path:
    destino = Path(destino)
    _escribir(destino, pr.a_json(p))
    return destino


def buscar(huella: str, otras: Iterable[Path] = ()) -> Optional[dict]:
    if not huella:
        return None
    for ruta in [None, *otras, carpeta() / PAPELERA]:
        try:
            for _r, p in _todos(ruta):
                if p["fingerprint"] == huella:
                    return p
        except OSError:
            continue
    return None
