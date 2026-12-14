from __future__ import annotations

import copy
from typing import Any

from karlos_core.deporte_sencillo import DeporteSencillo
from karlos_libre import generador
from karlos_libre import protocolo as pr


class LibrePack(DeporteSencillo):
    def __init__(self, protocolo: dict) -> None:
        self._protocolo = pr.con_huella(protocolo)
        super().__init__(generador.configuracion(self._protocolo),
                         generador.textos(self._protocolo))

    @property
    def huella(self) -> str:
        return self._protocolo["fingerprint"]

    def protocolo(self) -> dict:
        return copy.deepcopy(self._protocolo)

    def taxonomia(self) -> Any:
        from karlos_core.utils.config_loader import load_config_from_dict
        return load_config_from_dict(self._config)[0]

    def arbol(self) -> Any:
        from karlos_libre.arbol import ArbolLibre
        return ArbolLibre(self._protocolo)

    def registro_guardado(self) -> None:
        from karlos_libre import almacen
        almacen.marcar_usado(self._protocolo)

    def preguntas(self) -> tuple[tuple[str, str, tuple[str, ...]], ...]:
        return tuple((n["id"], n["question"], tuple(o["label"] for o in n["options"]))
                     for n in self._protocolo["levels"][1:])

    def informe_tecnico(self) -> dict[str, Any]:
        con_puntos = pr.nivel_de_puntos(self._protocolo) is not None
        return {
            "puntuadas": "Scored actions" if con_puntos else "",
            "puntos": "Points" if con_puntos else "",
            "sanciones": "",
            "sanciones_en_paradas": False,
            "preguntas": self.preguntas(),
        }

    def salidas(self) -> Any:
        from karlos_salidas.salidas import SALIDAS
        return SALIDAS
