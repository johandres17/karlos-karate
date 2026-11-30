from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from typing import Any, Callable, Optional, Protocol, runtime_checkable


@dataclass(frozen=True)
class Competidor:
    codigo: str
    etiqueta: str
    color: str


@dataclass(frozen=True)
class Puntuacion:
    codigo: str
    puntos: int
    nombre: str


def puntuaciones_de_configuracion(tabla: dict[str, dict[str, Any]]) -> tuple[Puntuacion, ...]:
    salida = []
    for codigo, datos in tabla.items():
        nombre = str(datos.get("label", codigo)).split("(")[0].split("[")[0].strip()
        salida.append(Puntuacion(codigo=codigo, puntos=int(datos.get("points", 0)),
                                 nombre=nombre or codigo))
    return tuple(salida)


@dataclass(frozen=True)
class Reglamento:
    puntuaciones: tuple[Puntuacion, ...]
    escalera_de_faltas: tuple[str, ...]
    duracion_s: float
    tipos_de_parada: tuple[str, ...]
    fase_de: Callable[[float], str]
    asaltos: int = 1

    @cached_property
    def _puntos_por_clave(self) -> dict[str, int]:
        tabla = {p.nombre.upper(): p.puntos for p in self.puntuaciones}
        tabla.update({p.codigo.upper(): p.puntos for p in self.puntuaciones})
        return tabla

    def puntos(self, codigo: str) -> int:
        return self._puntos_por_clave.get((codigo or "").upper(), 0)

    def grado(self, numero: int) -> str:
        if numero < 1:
            raise ValueError("las faltas se cuentan desde 1")
        return self.escalera_de_faltas[min(numero, len(self.escalera_de_faltas)) - 1]

    def fase(self, activo_s: float) -> str:
        return self.fase_de(activo_s)


@runtime_checkable
class Salidas(Protocol):
    def csv_del_combate(self) -> Any:
        pass
    def exportador(self) -> Any:
        pass
    def vista_informe(self, colors: Any, sport_meta: dict, parent: Any = None) -> Any:
        pass
    def informe_pdf(self, **datos: Any) -> str:
        pass
    def informe_entrenador(self) -> Any:
        pass
    def probar(self) -> tuple[bool, str]:
        pass
@runtime_checkable
class SportPack(Protocol):
    id: str
    nombre: str
    edicion: str
    competidores: tuple[Competidor, Competidor]
    reglamento: Reglamento

    def configuracion(self) -> dict[str, Any]:
        pass
    def taxonomia(self) -> Any:
        pass
    def arbol(self) -> Any:
        pass
    def es_sancion(self, anotacion: Any) -> bool:
        pass
    def tiempo_movimiento(self) -> Optional[dict[str, Any]]:
        pass
    def salidas(self) -> Salidas:
        pass
    def textos(self) -> dict[str, dict[str, str]]:
        pass
