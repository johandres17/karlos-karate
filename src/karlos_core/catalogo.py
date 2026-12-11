from __future__ import annotations

from typing import Callable, Optional

from karlos_core.deporte import SportPack


class Catalogo:
    def __init__(self) -> None:
        self._fabricas: dict[str, Callable[[], SportPack]] = {}
        self._paquetes: dict[str, SportPack] = {}
        self._activo: Optional[str] = None

    def registrar(self, id: str, fabrica: Callable[[], SportPack]) -> None:
        if id in self._fabricas:
            raise ValueError(f"el deporte {id!r} ya está registrado")
        self._fabricas[id] = fabrica

    def sustituir(self, id: str, fabrica: Callable[[], SportPack]) -> None:
        self._fabricas[id] = fabrica
        self._paquetes.pop(id, None)

    def retirar(self, id: str) -> None:
        self._fabricas.pop(id, None)
        self._paquetes.pop(id, None)
        if self._activo == id:
            self._activo = None

    def estado(self) -> tuple:
        return dict(self._fabricas), dict(self._paquetes), self._activo

    def reponer(self, estado: tuple) -> None:
        fabricas, paquetes, activo = estado
        self._fabricas = dict(fabricas)
        self._paquetes = dict(paquetes)
        self._activo = activo

    def registrados(self) -> tuple[str, ...]:
        return tuple(self._fabricas)

    def paquete(self, id: str) -> SportPack:
        if id not in self._paquetes:
            if id not in self._fabricas:
                hay = ", ".join(self._fabricas) or "ninguno"
                raise KeyError(f"deporte no registrado: {id!r} (registrados: {hay})")
            paquete = self._fabricas[id]()
            if paquete.id != id:
                raise ValueError(f"la fábrica de {id!r} devolvió el paquete de {paquete.id!r}")
            self._paquetes[id] = paquete
        return self._paquetes[id]

    def establecer(self, id: str) -> SportPack:
        paquete = self.paquete(id)
        self._activo = id
        return paquete

    def olvidar_activo(self) -> None:
        self._activo = None

    def activo(self) -> SportPack:
        if self._activo is not None:
            return self.paquete(self._activo)
        if not self._fabricas:
            raise LookupError("no hay ningún deporte en el catálogo: falta cargar la edición")
        return self.paquete(next(iter(self._fabricas)))


CATALOGO = Catalogo()

registrar = CATALOGO.registrar
registrados = CATALOGO.registrados
paquete = CATALOGO.paquete
establecer = CATALOGO.establecer
olvidar_activo = CATALOGO.olvidar_activo
activo = CATALOGO.activo


def etiqueta(codigo: str) -> str:
    for competidor in activo().competidores:
        if competidor.codigo == codigo:
            return competidor.etiqueta
    return codigo


def asistido_disponible() -> bool:
    return activo().arbol() is not None
