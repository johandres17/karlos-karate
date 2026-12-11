from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any, Iterable, Optional

from karlos_libre import protocolo as pr

ULTIMO_PROTOCOLO = "studio/ultimo_protocolo"


class Studio:
    id = pr.ID_DEPORTE
    nombre = "Studio"

    def subtitulo(self) -> str:
        from karlos_core.utils.i18n import I18n
        return I18n().t("studio.subtitulo")

    def comprobar(self, protocolo: Any) -> dict:
        if not isinstance(protocolo, dict):
            raise ValueError("the protocol is not a dictionary")
        p = pr.de_dict(protocolo)
        if p["name"] != protocolo.get("name") or p["version"] != protocolo.get("version"):
            raise ValueError("the protocol is not in its normal form")
        return p

    def activar(self, protocolo: dict) -> str:
        from functools import partial

        from karlos_core import catalogo
        from karlos_libre.pack import LibrePack
        p = self.comprobar(protocolo)
        catalogo.CATALOGO.sustituir(self.id, partial(LibrePack, p))
        return self.id

    def activo(self) -> Optional[dict]:
        from karlos_core import catalogo
        from karlos_core.deporte import protocolo_de
        if self.id not in catalogo.registrados():
            return None
        return protocolo_de(catalogo.paquete(self.id))

    def buscar(self, huella: str, junto_a: Iterable[Path] = ()) -> Optional[dict]:
        from karlos_libre import almacen
        return almacen.buscar(huella, junto_a)

    def instalar(self, protocolo: dict) -> dict:
        from karlos_libre import almacen
        existente = almacen.buscar(protocolo.get("fingerprint", ""))
        if existente is not None:
            return existente
        destino = almacen.carpeta() / f".import-{uuid.uuid4().hex}.json"
        destino.write_text(pr.a_json(protocolo), encoding="utf-8")
        try:
            return almacen.importar(destino)
        finally:
            destino.unlink(missing_ok=True)

    def elegir(self, parent: Any = None, marco: Any = None) -> Optional[str]:
        from karlos_core import identidad
        from karlos_libre.vistas import DialogoProtocolos
        dialogo = DialogoProtocolos(parent)
        dialogo._marco = marco
        ultimo = str(identidad.ajustes().value(ULTIMO_PROTOCOLO, "") or "")
        dialogo.seleccionar(ultimo)
        if not dialogo.exec() or dialogo.elegido is None:
            return None
        identidad.ajustes().setValue(ULTIMO_PROTOCOLO, dialogo.elegido["id"])
        return self.activar(dialogo.elegido)


STUDIO = Studio()
