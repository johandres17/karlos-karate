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
FALTAS_DEL_PANEL = (("Contact", "C", "Contact"), ("Target", "V", "Target"),
                    ("Illegal", "⇧D", "Illegal Tech"), ("Procedure", "H", "Procedure"))


def _fase(activo_s: float) -> str:
    from karlos_karate import calculos_salida
    return calculos_salida._fase(activo_s)


class KaratePack:
    id = "karate"
    nombre = "Karate"

    def __init__(self) -> None:
        cfg = _config_karate()
        from karlos_karate import calculos_salida
        deporte = cfg["sport"]
        self.competidores = (
            Competidor(codigo=deporte["athlete_a_label"], etiqueta=deporte["athlete_a_label"], color="aka"),
            Competidor(codigo=deporte["athlete_b_label"], etiqueta=deporte["athlete_b_label"], color="ao"),
        )
        self.reglamento = Reglamento(
            puntuaciones=puntuaciones_de_configuracion(cfg["scoring"]),
            escalera_de_faltas=ESCALERA_WKF_2026,
            duracion_s=float(calculos_salida.COMBATE_S),
            tipos_de_parada=tuple(p["name"] for p in cfg["referee_stop_types"]),
            fase_de=_fase,
        )

    def configuracion(self) -> dict[str, Any]:
        return _config_karate()

    def comprobar_accion(self, tecnica: str, guardia: str) -> Optional[str]:
        if tecnica == "Tsuki" and not guardia:
            return "pro.tsuki_sin_guardia"
        return None

    def taxonomia(self) -> Any:
        from karlos_core.utils.config_loader import load_config
        return load_config(self.id)[0]

    def faltas_del_panel(self) -> tuple[tuple[str, str, str], ...]:
        return FALTAS_DEL_PANEL

    def vocabulario(self) -> list[tuple]:
        from karlos_core.vocabulario import de_arbol, de_configuracion
        return de_configuracion(self) + de_arbol(self, self.arbol())

    def codigos_renombrados(self) -> dict[str, dict[str, str]]:
        from karlos_karate.karate_config import SIN_SEGUIMIENTO
        return {"follow_up": {"None": SIN_SEGUIMIENTO}}

    def descripcion_de_sancion(self) -> str:
        from karlos_karate import calculos_salida
        return calculos_salida.DESCRIPCION_DE_SANCION

    def arbol(self) -> Any:
        from karlos_karate.guided_tree import ArbolGuiado
        return ArbolGuiado()

    def es_sancion(self, anotacion: Any) -> bool:
        from karlos_karate import calculos_salida
        return calculos_salida.es_sancion(anotacion)

    def informe_tecnico(self) -> dict[str, Any]:
        return {
            "tactica": ("Tactical context", ("Combination", "Counter", "Anticipation", "Direct")),
            "pierna": ("Limb", ("Lead", "Rear")),
            "lado": ("Side", ("Right", "Left")),
            "zona": ("Target level", ("Jodan", "Chudan", "Gedan")),
        }

    def tiempo_movimiento(self) -> Optional[dict[str, Any]]:
        datos = _config_karate().get("time_motion")
        return dict(datos) if datos else None

    def salidas(self) -> Salidas:
        from karlos_salidas.salidas import SALIDAS
        return SALIDAS

    def textos(self) -> dict[str, dict[str, str]]:
        from karlos_karate.textos import TEXTOS
        return TEXTOS
