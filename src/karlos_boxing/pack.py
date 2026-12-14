from __future__ import annotations

from typing import Any

from karlos_core.deporte_sencillo import DeporteSencillo


class BoxingPack(DeporteSencillo):
    def __init__(self) -> None:
        from karlos_boxing.boxing_config import SPORT_CONFIG
        from karlos_boxing.textos import TEXTOS
        super().__init__(SPORT_CONFIG, TEXTOS)

    def arbol(self) -> Any:
        from karlos_boxing.guided_tree import ArbolBoxeo
        return ArbolBoxeo()

    def codigos_renombrados(self) -> dict[str, dict[str, str]]:
        from karlos_core.vocabulario import parada
        return {"referee_stop": {p["name"]: parada(p["name"]) for p in self._config["referee_stop_types"]}}

    def dictamenes(self) -> list[str]:
        from karlos_boxing.guided_tree import _FINALES, _final_legible
        return [_final_legible(c) for c in _FINALES]

    def tacticas(self) -> list[str]:
        from karlos_boxing.guided_tree import _TACTICAS
        return list(_TACTICAS)

    def informe_tecnico(self) -> dict[str, Any]:
        from karlos_boxing.guided_tree import _FINALES, _TACTICAS, _ZONAS, _final_legible
        finales = tuple((_final_legible(c), _final_legible(c)) for c in _FINALES)
        return {
            "tactica": ("Tactical action", tuple(_TACTICAS)),
            "zona": ("Target", tuple(_ZONAS)),
            "resultados": finales,
            "puntuadas": "Punches landed",
            "puntos": "",
            "sanciones": "Warnings",
            "sanciones_en_paradas": True,
        }

    def salidas(self) -> Any:
        from karlos_salidas.salidas import SALIDAS
        return SALIDAS
