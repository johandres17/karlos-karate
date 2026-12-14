from __future__ import annotations

from dataclasses import dataclass, field

from karlos_core.models.no_identificable import MOTIVOS
from karlos_core.utils.i18n import I18n
from karlos_kickboxing.kickboxing_config import SPORT_CONFIG


def _t(clave: str, **kw) -> str:
    return I18n().t(clave, **kw)


@dataclass(frozen=True)
class Paso:
    pregunta: str
    opciones: list[tuple[str, str]]
    grupos: tuple[tuple[int, str], ...] = ()


_ROTULOS = {
    "Attack": "kb.t_ataque",
    "Counter": "kb.t_contra",
    "Anticipation": "kb.t_anticipacion",
    "Combination": "kb.t_combinacion",
    "Lead": "kb.l_delante",
    "Rear": "kb.l_detras",
    "Hand": "kb.m_mano",
    "Foot": "kb.m_pie",
    "Body": "kb.m_cuerpo",
    "Holding and wrestling": "kb.f_agarre",
    "Illegal strike": "kb.f_golpe",
    "Conduct": "kb.f_conducta",
}


def _r(valor: str) -> str:
    clave = _ROTULOS.get(valor)
    return _t(clave) if clave else valor


def _del_config() -> dict[str, tuple[str, str, dict]]:
    salida: dict[str, tuple[str, str, dict]] = {}
    for grupo in SPORT_CONFIG["taxonomy"]:
        for tecnica in grupo["techniques"]:
            salida[tecnica["name"]] = (grupo["name"], grupo["category"],
                                       dict(tecnica.get("levels_config") or {}))
    return salida


def _del_grupo(nombre: str) -> list[str]:
    return [t["name"] for g in SPORT_CONFIG["taxonomy"] if g["name"] == nombre
            for t in g["techniques"]]


_META = _del_config()
_FAMILIAS = {"golpe": ("kb.q_golpe", _del_grupo("PUNCHES")),
             "patada": ("kb.q_patada", _del_grupo("KICKS")),
             "rodilla": ("kb.q_rodilla", _del_grupo("KNEES")),
             "defensa": ("kb.q_defensa", _del_grupo("DEFENSE"))}
_FALTAS_POR_FAMILIA: dict[str, list[str]] = {
    "Holding and wrestling": ["Holding", "Grabbing the Leg", "Clinching", "Wrestling",
                              "Throwing", "Pushing", "Holding the Ropes"],
    "Illegal strike": ["Head Butt", "Elbow Attack", "Open Hand Attack", "Forearm Attack",
                       "Shoulder Attack", "Groin Attack", "Attack to the Back of Head",
                       "Attack to Illegal Target", "Illegal Leg Attack",
                       "Attack on Downed Opponent"],
    "Conduct": ["Attack After Break", "Turning Away", "Avoiding Fight", "Ducking Below the Waist",
                "Falling Down", "Spitting the Mouth Guard", "Unsportsmanlike Conduct",
                "Leaving the Ring"],
}
_FALTAS = _del_grupo("FOULS")
_ZONAS = list(SPORT_CONFIG["levels"])
_LADOS = ["Lead", "Rear"]
_PARADAS = [p["name"] for p in SPORT_CONFIG["referee_stop_types"]]
_FINALES = list(SPORT_CONFIG["scoring"])
_TACTICAS = list(_META["Jab"][2]["Action"])
_ZONA_PIERNA = "Leg Zone"


def _final_legible(codigo: str) -> str:
    return codigo.capitalize()


def _es_ataque(tecnica: str | None) -> bool:
    return bool(tecnica) and tecnica in _META and _META[tecnica][1] == "ATTACK"


def _preguntas_tras_la_tecnica(tecnica: str) -> int:
    dims = _META[tecnica][2]
    n = int(len(dims.get("Stance", [])) > 1) + int(len(dims.get("Target", [])) > 1)
    n += int(_ZONA_PIERNA in dims) + int("Limb" in dims)
    return n + 2 * int(_es_ataque(tecnica))


@dataclass
class ArbolKickboxing:
    familia: str | None = None
    tecnica: str | None = None
    lado: str | None = None
    zona: str | None = None
    zona_pierna: str | None = None
    tactica: str | None = None
    limbo: str | None = None
    final: str | None = None
    parada: str | None = None
    motivo: str | None = None
    _ruta: list[str] = field(default_factory=list)
    _elegido: list[str] = field(default_factory=list)

    def copiar(self) -> "ArbolKickboxing":
        return ArbolKickboxing(
            familia=self.familia, tecnica=self.tecnica, lado=self.lado, zona=self.zona,
            zona_pierna=self.zona_pierna, tactica=self.tactica, limbo=self.limbo,
            final=self.final, parada=self.parada, motivo=self.motivo,
            _ruta=list(self._ruta), _elegido=list(self._elegido))

    def paso_actual(self) -> Paso | None:
        if not self._ruta:
            opciones = [(_t("kb.golpe"), "golpe"), (_t("kb.patada"), "patada"),
                        (_t("kb.rodilla"), "rodilla"), ("Foot Sweep", "K:Foot Sweep"),
                        (_t("kb.defensa"), "defensa"), ("Feint", "K:Feint"),
                        ("Clinch", "K:Clinch"), (_t("kb.falta"), "falta"),
                        (_t("kb.arbitro"), "parada"), (_t("kb.no_ident"), "no_ident")]
            return Paso(_t("kb.q_accion"), opciones,
                        ((0, _t("kb.g_ataca")), (4, _t("kb.g_defiende")),
                         (5, _t("kb.g_tactica")), (7, _t("kb.g_arbitro"))))

        rama = self._ruta[0]
        if rama in _FAMILIAS and self.tecnica is None:
            pregunta, tecnicas = _FAMILIAS[rama]
            return Paso(_t(pregunta), [(n, f"K:{n}") for n in tecnicas])
        if rama == "falta":
            if self.familia is None:
                return Paso(_t("kb.q_familia_falta"),
                            [(_r(f), f"FF:{f}") for f in _FALTAS_POR_FAMILIA])
            if self.tecnica is None:
                return Paso(_t("kb.q_falta"),
                            [(f, f"K:{f}") for f in _FALTAS_POR_FAMILIA[self.familia]])
            return None
        if rama == "parada":
            if self.parada is None:
                return Paso(_t("kb.q_parada"), [(p, f"P:{p}") for p in _PARADAS])
            return None
        if rama == "no_ident":
            if self.motivo is None:
                return Paso(_t("kb.q_motivo"), list(MOTIVOS))
            return None
        if self.tecnica is None:
            return None

        dims = _META[self.tecnica][2]
        if "Limb" in dims and self.limbo is None:
            return Paso(_t("kb.q_limbo"), [(_r(m), f"M:{m}") for m in dims["Limb"]])
        if len(dims.get("Stance", [])) > 1 and self.lado is None:
            return Paso(_t("kb.q_lado"), [(_r(x), f"L:{x}") for x in dims["Stance"]])
        if len(dims.get("Target", [])) > 1 and self.zona is None:
            return Paso(_t("kb.q_zona"), [(z, f"Z:{z}") for z in dims["Target"]])
        if _ZONA_PIERNA in dims and self.zona_pierna is None:
            return Paso(_t("kb.q_zona_pierna"), [(z, f"LZ:{z}") for z in dims[_ZONA_PIERNA]])
        if not _es_ataque(self.tecnica):
            return None
        if self.tactica is None:
            return Paso(_t("kb.q_contexto"), [(_r(x), f"T:{x}") for x in dims["Action"]])
        if self.final is None:
            return Paso(_t("kb.q_final"), [(_final_legible(c), f"R:{c}") for c in _FINALES])
        return None

    def profundidad(self) -> tuple[int, int]:
        rama = self._ruta[0] if self._ruta else ""
        if self.tecnica and rama not in ("parada", "no_ident", "falta"):
            previstos = int(rama in _FAMILIAS) + 1 + _preguntas_tras_la_tecnica(self.tecnica)
        elif rama in ("defensa", "parada", "no_ident"):
            previstos = 2
        elif rama == "falta":
            previstos = 3
        else:
            previstos = 5
        return min(len(self._ruta) + 1, previstos), previstos

    def elegir(self, clave: str) -> None:
        paso = self.paso_actual()
        if paso is not None:
            for etiqueta, k in paso.opciones:
                if k == clave:
                    self._elegido.append(etiqueta)
                    break
        self._ruta.append(clave)
        if clave.startswith("K:"):
            self.tecnica = clave[2:]
            dims = _META[self.tecnica][2]
            if len(dims.get("Stance", [])) == 1:
                self.lado = dims["Stance"][0]
            if len(dims.get("Target", [])) == 1:
                self.zona = dims["Target"][0]
        elif clave.startswith("FF:"):
            self.familia = clave[3:]
        elif clave.startswith("LZ:"):
            self.zona_pierna = clave[3:]
        elif clave.startswith("L:"):
            self.lado = clave[2:]
        elif clave.startswith("Z:"):
            self.zona = clave[2:]
        elif clave.startswith("T:"):
            self.tactica = clave[2:]
        elif clave.startswith("M:"):
            self.limbo = clave[2:]
        elif clave.startswith("R:"):
            self.final = clave[2:]
        elif clave.startswith("P:"):
            self.parada = self.tecnica = clave[2:]
        elif clave == "no_ident":
            self.tecnica = "Unidentifiable"
        elif clave.startswith("Mot:"):
            self.motivo = clave[4:]

    def retroceder(self) -> bool:
        if not self._ruta:
            return False
        fuera = self._ruta.pop()
        if self._elegido:
            self._elegido.pop()
        if fuera.startswith("K:"):
            self.tecnica = self.lado = self.zona = None
        elif fuera.startswith("FF:"):
            self.familia = None
        elif fuera.startswith("LZ:"):
            self.zona_pierna = None
        elif fuera.startswith("L:"):
            self.lado = None
        elif fuera.startswith("Z:"):
            self.zona = None
        elif fuera.startswith("T:"):
            self.tactica = None
        elif fuera.startswith("M:"):
            self.limbo = None
        elif fuera.startswith("R:"):
            self.final = None
        elif fuera.startswith("P:"):
            self.parada = self.tecnica = None
        elif fuera == "no_ident":
            self.tecnica = None
        elif fuera.startswith("Mot:"):
            self.motivo = None
        return True

    def respuestas(self) -> list[str]:
        return list(self._elegido)

    @property
    def descartada(self) -> bool:
        return False

    @property
    def completa(self) -> bool:
        if self.no_identificable:
            return self.motivo is not None
        return self.tecnica is not None and self.paso_actual() is None

    @property
    def no_identificable(self) -> bool:
        return self._ruta[:1] == ["no_ident"]

    @property
    def pide_motivo_escrito(self) -> bool:
        return self.motivo == "Other"

    @property
    def es_falta(self) -> bool:
        return False

    @property
    def falta_tipo(self) -> str | None:
        return None

    @property
    def falta(self) -> bool:
        return False

    @property
    def falta_del_ataque(self) -> str:
        return ""

    @property
    def puntuo(self) -> bool:
        return False

    @property
    def codigo_de_puntuacion(self) -> str | None:
        return self.final

    @property
    def guardia(self) -> str | None:
        return self.lado

    @property
    def nivel(self) -> str | None:
        return self.zona

    @property
    def tipo_de_parada(self) -> str:
        return self.parada or ""

    def resultado(self) -> tuple[str, str, str, str]:
        if not self.tecnica:
            raise ValueError("el recorrido no ha llegado a ninguna técnica")
        if self.parada:
            grupo, categoria = "REFEREE", "REFEREE STOP"
        else:
            grupo, categoria, _dims = _META[self.tecnica]
        partes = []
        if self.tactica:
            partes.append(f"Action: {self.tactica}")
        if self.lado:
            partes.append(f"Stance: {self.lado}")
        if self.zona:
            partes.append(f"Target: {self.zona}")
        if self.zona_pierna:
            partes.append(f"{_ZONA_PIERNA}: {self.zona_pierna}")
        if self.limbo:
            partes.append(f"Limb: {self.limbo}")
        if self.final:
            partes.append(f"Contact: {_final_legible(self.final)}")
        if self.motivo:
            partes.append(f"Reason: {self.motivo}")
        return self.tecnica, " | ".join(partes), categoria, grupo
