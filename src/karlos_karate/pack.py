from __future__ import annotations

from functools import lru_cache
from typing import Any, Optional

from karlos_core.deporte import (
    Competidor,
    Reglamento,
    Salidas,
    puntuaciones_de_configuracion,
)


@lru_cache(maxsize=1)
def _config_karate() -> dict:
    from karlos_karate import karate_config
    return karate_config.SPORT_CONFIG


ESCALERA_WKF_2026 = ("CHUI-1", "CHUI-2", "CHUI-3", "HANSOKU-CHUI", "HANSOKU")


def _fase(activo_s: float) -> str:
    from karlos_karate import csv_combate
    return csv_combate._fase(activo_s)


class KaratePack:
    id = "karate"
    nombre = "Karate"
    edicion = "Karlos Karate"

    def __init__(self) -> None:
        cfg = _config_karate()
        from karlos_karate import csv_combate
        deporte = cfg["sport"]
        self.competidores = (
            Competidor(codigo=deporte["athlete_a_label"], etiqueta=deporte["athlete_a_label"], color="aka"),
            Competidor(codigo=deporte["athlete_b_label"], etiqueta=deporte["athlete_b_label"], color="ao"),
        )
        self.reglamento = Reglamento(
            puntuaciones=puntuaciones_de_configuracion(cfg["scoring"]),
            escalera_de_faltas=ESCALERA_WKF_2026,
            duracion_s=float(csv_combate.COMBATE_S),
            tipos_de_parada=tuple(p["name"] for p in cfg["referee_stop_types"]),
            fase_de=_fase,
        )

    def configuracion(self) -> dict[str, Any]:
        return _config_karate()

    def taxonomia(self) -> Any:
        from karlos_core.utils.config_loader import load_config
        return load_config(self.id)[0]

    def arbol(self) -> Any:
        from karlos_karate.guided_tree import ArbolGuiado
        return ArbolGuiado()

    def es_sancion(self, anotacion: Any) -> bool:
        from karlos_karate import csv_combate
        return csv_combate.es_sancion(anotacion)

    def tiempo_movimiento(self) -> Optional[dict[str, Any]]:
        datos = _config_karate().get("time_motion")
        return dict(datos) if datos else None

    def salidas(self) -> Salidas:
        from karlos_karate.salidas import SALIDAS
        return SALIDAS

    def textos(self) -> dict[str, dict[str, str]]:
        from karlos_karate.textos import TEXTOS
        return TEXTOS
