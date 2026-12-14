from __future__ import annotations

from functools import partial
from typing import Any

from karlos_core.deporte import Competidor, Reglamento, puntuaciones_de_configuracion
from karlos_core.formato import PRIMERO, SEGUNDO


def asalto(activo_s: float, *, asalto_s: float, asaltos: int) -> str:
    if activo_s < 0:
        activo_s = 0.0
    return f"Round_{min(int(activo_s // asalto_s), asaltos) + 1}"


class DeporteSencillo:
    id: str
    nombre: str

    def __init__(self, config: dict[str, Any], textos: dict[str, dict[str, str]]) -> None:
        self._config = config
        self._textos = textos
        deporte = config["sport"]
        self.id = deporte["id"]
        self.nombre = deporte["name"]
        self.competidores = (
            Competidor(codigo=PRIMERO, etiqueta=deporte["athlete_a_label"], color="aka"),
            Competidor(codigo=SEGUNDO, etiqueta=deporte["athlete_b_label"], color="ao"),
        )
        reglas = config["rules"]
        asalto_s = float(reglas["round_s"])
        asaltos = int(reglas["rounds"])
        self.reglamento = Reglamento(
            puntuaciones=puntuaciones_de_configuracion(config["scoring"]),
            escalera_de_faltas=tuple(reglas["sanctions"]),
            duracion_s=asalto_s * asaltos,
            tipos_de_parada=tuple(p["name"] for p in config["referee_stop_types"]),
            fase_de=partial(asalto, asalto_s=asalto_s, asaltos=asaltos),
            asaltos=asaltos,
        )
        self._marcas_de_sancion = tuple(m.lower() for m in reglas["sanction_marks"])

    def configuracion(self) -> dict[str, Any]:
        return self._config

    def taxonomia(self) -> Any:
        from karlos_core.utils.config_loader import load_config
        return load_config(self.id)[0]

    def arbol(self) -> None:
        return None

    def tiempo_movimiento(self) -> "dict[str, Any] | None":
        datos = self._config.get("time_motion")
        return dict(datos) if datos else None

    def es_sancion(self, anotacion: Any) -> bool:
        texto = f"{anotacion.category} {anotacion.technique}".lower()
        return any(marca in texto for marca in self._marcas_de_sancion)

    def descripcion_de_sancion(self) -> str:
        if not self._marcas_de_sancion:
            return "none: this sport counts no record as a sanction"
        marcas = [f"“{m}”" for m in self._marcas_de_sancion]
        lista = marcas[0] if len(marcas) == 1 else ", ".join(marcas[:-1]) + " or " + marcas[-1]
        return f"records whose category followed by the action contains {lista} (ignoring case)"

    def vocabulario(self) -> list[tuple]:
        from karlos_core.vocabulario import de_arbol, de_configuracion
        return de_configuracion(self) + de_arbol(self, self.arbol())

    def textos(self) -> dict[str, dict[str, str]]:
        return self._textos
