from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from karlos_core import catalogo


class _Configuraciones(Mapping):
    def __getitem__(self, id: str) -> dict[str, Any]:
        if id not in catalogo.registrados():
            raise KeyError(id)
        return catalogo.paquete(id).configuracion()

    def __iter__(self):
        return iter(catalogo.registrados())

    def __len__(self) -> int:
        return len(catalogo.registrados())


class _Lista(Sequence):
    def _filas(self) -> list[dict[str, str]]:
        return [{"id": id, "name": cfg["sport"]["name"], "short": cfg["sport"]["short"]}
                for id, cfg in SPORTS.items()]

    def __getitem__(self, i):
        return self._filas()[i]

    def __len__(self) -> int:
        return len(catalogo.registrados())


SPORTS: Mapping[str, dict[str, Any]] = _Configuraciones()
SPORT_LIST: Sequence[dict[str, str]] = _Lista()
