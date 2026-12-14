from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class Asaltos:
    total: int = 1
    inicios: list[Optional[int]] = field(default_factory=list)
    finales: list[Optional[int]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.total = max(1, int(self.total))
        self.inicios = (list(self.inicios) + [None] * self.total)[:self.total]
        self.finales = (list(self.finales) + [None] * self.total)[:self.total]

    def inicio(self, n: int) -> Optional[int]:
        return self.inicios[n - 1] if 1 <= n <= self.total else None

    def fin(self, n: int) -> Optional[int]:
        return self.finales[n - 1] if 1 <= n <= self.total else None

    def completo(self, n: int) -> bool:
        return self.inicio(n) is not None and self.fin(n) is not None

    @property
    def inicio_del_combate(self) -> Optional[int]:
        marcados = [f for f in self.inicios if f is not None]
        return min(marcados) if marcados else None

    @property
    def fin_del_combate(self) -> Optional[int]:
        marcados = [f for f in self.finales if f is not None]
        return max(marcados) if marcados else None

    def de_fotograma(self, frame: int) -> int:
        frame = int(frame)
        for n in range(1, self.total + 1):
            ini, fin = self.inicio(n), self.fin(n)
            if ini is None:
                continue
            if frame >= ini and (fin is None or frame <= fin):
                return n
        return 0

    @property
    def en_curso(self) -> int:
        for n in range(1, self.total + 1):
            if self.inicio(n) is None or self.fin(n) is None:
                return n
        return self.total

    @property
    def marcados(self) -> int:
        return sum(1 for n in range(1, self.total + 1) if self.completo(n))

    def marcar_inicio(self, n: int, frame: int) -> None:
        if 1 <= n <= self.total:
            self.inicios[n - 1] = int(frame)

    def marcar_fin(self, n: int, frame: int) -> None:
        if 1 <= n <= self.total:
            self.finales[n - 1] = int(frame)

    def borrar(self, n: int) -> None:
        if 1 <= n <= self.total:
            self.inicios[n - 1] = self.finales[n - 1] = None

    def a_lista(self) -> list[dict[str, Any]]:
        return [{"asalto": n, "inicio": self.inicio(n), "fin": self.fin(n)}
                for n in range(1, self.total + 1)]

    @classmethod
    def de_lista(cls, filas: Any, total: int) -> "Asaltos":
        asaltos = cls(total=total)
        for fila in (filas or []):
            try:
                n = int(fila["asalto"])
            except (TypeError, KeyError, ValueError):
                continue
            if fila.get("inicio") is not None:
                asaltos.marcar_inicio(n, fila["inicio"])
            if fila.get("fin") is not None:
                asaltos.marcar_fin(n, fila["fin"])
        return asaltos

    def resumen(self, fps: float = 30.0) -> str:
        def reloj(frame: Optional[int]) -> str:
            if frame is None:
                return "—"
            s = int(frame / max(fps, 1.0))
            return f"{s // 60:d}:{s % 60:02d}"

        return " · ".join(f"A{n} {reloj(self.inicio(n))}–{reloj(self.fin(n))}"
                          for n in range(1, self.total + 1))
