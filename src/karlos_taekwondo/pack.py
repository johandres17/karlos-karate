from __future__ import annotations

from typing import Any

from karlos_core.deporte_sencillo import DeporteSencillo

_SANCION = "gam-jeom"


class TaekwondoPack(DeporteSencillo):
    def __init__(self) -> None:
        from karlos_taekwondo.taekwondo_config import SPORT_CONFIG
        from karlos_taekwondo.textos import TEXTOS
        super().__init__(SPORT_CONFIG, TEXTOS)

    def arbol(self) -> Any:
        from karlos_taekwondo.guided_tree import ArbolTaekwondo
        return ArbolTaekwondo()

    def es_sancion(self, anotacion: Any) -> bool:
        if getattr(anotacion, "category", "") != "REFEREE STOP":
            return False
        tecnica = (getattr(anotacion, "technique", "") or "").strip().lower()
        if tecnica in {e.strip().lower() for e in self._etiquetas_automaticas()}:
            return False
        return _SANCION in tecnica

    def _etiquetas_automaticas(self) -> tuple[str, str]:
        from karlos_core.controllers.annotation_flow_controller import etiquetas_del_gam_jeom
        return etiquetas_del_gam_jeom(self._config.get("gam_jeom") or {})

    def codigos_renombrados(self) -> dict[str, dict[str, str]]:
        from karlos_taekwondo.taekwondo_config import SIN_ZONA
        return {"target": {"None": SIN_ZONA}, "level": {"None": SIN_ZONA}}

    def descripcion_de_sancion(self) -> str:
        automaticas = " and ".join(f"“{e}”" for e in self._etiquetas_automaticas())
        return (f"referee stop records whose action contains “{_SANCION}” (ignoring case), except the "
                f"automatic records that give the points to the opponent ({automaticas})")

    def vocabulario(self) -> list[tuple]:
        from karlos_core.controllers.annotation_flow_controller import puntos_del_gam_jeom
        from karlos_core.vocabulario import PARADA
        salida = super().vocabulario()
        for p in self._config["referee_stop_types"]:
            if "Gam-jeom" in p["name"]:
                codigo, etiqueta = puntos_del_gam_jeom(p["name"], self._config.get("gam_jeom") or {})
                salida += [("category", PARADA), ("subcategory", "Gam-jeom"), ("technique", etiqueta), ("score", codigo)]
        return salida

    def informe_tecnico(self) -> dict[str, Any]:
        return {
            "tactica": ("Tactical action", (
                "Direct Attack", "Indirect Attack", "Melee", "Correction",
                "Anticipatory Counterattack", "Simultaneous Counterattack",
                "Subsequent Counterattack", "Dodge", "Block", "Cut")),
            "pierna": ("Leg", ("Front Leg", "Rear Leg")),
            "lado": ("Side", ("Right", "Left", "Neutral")),
            "zona": ("Strike area", ("Head", "Trunk")),
            "resultados": (("Score", "Scored"), ("NoScore", "No point"), ("Foul", "Gam-jeom")),
            "puntos_de_sancion": "Points from the opponent's gam-jeom",
            "sanciones": "Gam-jeom conceded",
            "sanciones_en_paradas": True,
        }

    def salidas(self) -> Any:
        from karlos_salidas.salidas import SALIDAS
        return SALIDAS
