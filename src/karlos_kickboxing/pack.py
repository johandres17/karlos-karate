from __future__ import annotations

from typing import Any

from karlos_core.deporte_sencillo import DeporteSencillo


class KickboxingPack(DeporteSencillo):
    def __init__(self) -> None:
        from karlos_kickboxing.kickboxing_config import SPORT_CONFIG
        from karlos_kickboxing.textos import TEXTOS
        super().__init__(SPORT_CONFIG, TEXTOS)

    def arbol(self) -> Any:
        from karlos_kickboxing.guided_tree import ArbolKickboxing
        return ArbolKickboxing()

    def dictamenes(self) -> list[str]:
        from karlos_kickboxing.guided_tree import _FINALES, _final_legible
        return [_final_legible(c) for c in _FINALES]

    def tacticas(self) -> list[str]:
        from karlos_kickboxing.guided_tree import _TACTICAS
        return list(_TACTICAS)

    def informe_tecnico(self) -> dict[str, Any]:
        from karlos_kickboxing.guided_tree import _FINALES, _LADOS, _TACTICAS, _ZONAS, _final_legible
        finales = tuple((_final_legible(c), _final_legible(c)) for c in _FINALES)
        return {
            "tactica": ("Tactical context", tuple(_TACTICAS)),
            "pierna": ("Limb", tuple(_LADOS)),
            "zona": ("Target", tuple(_ZONAS)),
            "resultados": finales,
            "puntuadas": "Techniques scored",
            "puntos": "Points",
            "sanciones": "Official warnings and minus points",
            "sanciones_en_paradas": True,
        }

    def salidas(self) -> Any:
        from karlos_salidas.salidas import SALIDAS
        return SALIDAS
