from __future__ import annotations

from dataclasses import dataclass, field

from karlos_core.models.no_identificable import MOTIVOS
from karlos_core.utils.i18n import I18n
from karlos_taekwondo.taekwondo_config import SIN_ZONA, SPORT_CONFIG


def _t(clave: str, **kw) -> str:
    return I18n().t(clave, **kw)


@dataclass(frozen=True)
class Paso:
    pregunta: str
    opciones: list[tuple[str, str]]
    grupos: tuple[tuple[int, str], ...] = ()


_ROTULOS = {
    "Direct Attack": "tkd.t_directo",
    "Indirect Attack": "tkd.t_indirecto",
    "Anticipatory Counterattack": "tkd.t_anticipado",
    "Simultaneous Counterattack": "tkd.t_simultaneo",
    "Subsequent Counterattack": "tkd.t_posterior",
    "Melee": "tkd.t_cuerpo",
    "Correction": "tkd.t_correccion",
    "Feint": "tkd.t_finta",
    "Dodge": "tkd.t_esquiva",
    "Cut": "tkd.t_corte",
    "Arm Block": "tkd.t_bloqueo_brazo",
    "Leg Block": "tkd.t_bloqueo_pierna",
    "No Technique": "tkd.f_ninguna",
    "LINEAR KICKS": "tkd.f_lineal",
    "CIRCULAR KICKS": "tkd.f_circular",
    "TURNING KICKS": "tkd.f_giratoria",
    "PUNCHES": "tkd.f_puno",
    "NO TECHNIQUE": "tkd.f_ninguna",
    "Front Leg": "tkd.p_del",
    "Rear Leg": "tkd.p_atr",
    "Right": "tkd.l_der",
    "Left": "tkd.l_izq",
    "Neutral": "tkd.l_nin",
    "Head": "tkd.z_cabeza",
    "Trunk": "tkd.z_tronco",
    SIN_ZONA: "tkd.z_ninguna",
    "Upper Limb": "tkd.m_brazo",
    "Lower Limb": "tkd.m_pierna",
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


_META = _del_config()

_FAMILIAS: list[tuple[str, list[str]]] = [
    (g["name"], [t["name"] for t in g["techniques"]])
    for g in SPORT_CONFIG["taxonomy"] if g["category"] == "ATTACK"
]
_PUNTOS_DE = {codigo: int(v["points"]) for codigo, v in SPORT_CONFIG["scoring"].items()}
_REGLAS_DE = {g["name"]: dict(g.get("scoring_rules") or {})
              for g in SPORT_CONFIG["taxonomy"]}

_CON_CADENA = list(
    _META["Dollyeo-chagi"][2]["Action"]
)
_TACTICA_ATAQUE = [t for t in _CON_CADENA if t != "Cut"]
_CONTRAS = [t for t in _TACTICA_ATAQUE if t.endswith("Counterattack")]
_DIRECTAS = [t for t in _TACTICA_ATAQUE if t not in _CONTRAS]

_DEFENSAS = {"Dodge": ["Dodge"], "Block": ["Arm Block", "Leg Block"]}

_EN_PANTALLA = ["Direct Attack", "Indirect Attack"]
_DETRAS = [t for t in _DIRECTAS if t not in _EN_PANTALLA]


_PARADAS = [p["name"] for p in SPORT_CONFIG["referee_stop_types"]]
_ACTOS = [t["name"] for g in SPORT_CONFIG["taxonomy"]
          if g["name"] == "PROHIBITED ACTS" for t in g["techniques"]]


def _puntos(tecnica: str, zona: str | None) -> int:
    grupo = _META[tecnica][0]
    codigo = _REGLAS_DE.get(grupo, {}).get(zona or "")
    return _PUNTOS_DE.get(codigo, 0) if codigo else 0


@dataclass
class ArbolTaekwondo:
    tactica: str | None = None
    familia: str | None = None
    tecnica: str | None = None
    pierna: str | None = None
    lado: str | None = None
    zona: str | None = None
    limbo: str | None = None
    final: str | None = None
    acto: str | None = None
    parada: str | None = None
    motivo: str | None = None
    _ruta: list[str] = field(default_factory=list)
    _elegido: list[str] = field(default_factory=list)

    def copiar(self) -> "ArbolTaekwondo":
        return ArbolTaekwondo(
            tactica=self.tactica, familia=self.familia, tecnica=self.tecnica,
            pierna=self.pierna, lado=self.lado, zona=self.zona, limbo=self.limbo,
            final=self.final, acto=self.acto, parada=self.parada, motivo=self.motivo,
            _ruta=list(self._ruta), _elegido=list(self._elegido))

    def paso_actual(self) -> Paso | None:
        if not self._ruta:
            opciones = [(_r(t), f"T:{t}") for t in _EN_PANTALLA]
            opciones.append((_t("tkd.contra"), "contra"))
            opciones.append((_r("Feint"), "K:Feint"))
            opciones.append((_t("tkd.otra_accion"), "otra_accion"))
            opciones += [(_r("Dodge"), "D:Dodge"), (_t("tkd.bloqueo"), "bloqueo"),
                         (_r("Cut"), "D:Cut")]
            opciones += [(_t("tkd.kalyeo"), "parada"),
                         (_t("tkd.no_ident"), "no_ident")]
            return Paso(_t("tkd.q_accion"), opciones,
                        ((0, _t("tkd.g_ataca")), (5, _t("tkd.g_defiende")),
                         (8, _t("tkd.g_arbitro"))))

        rama = self._ruta[0]
        if rama == "contra" and self.tactica is None:
            return Paso(_t("tkd.q_contra"), [(_r(t), f"T:{t}") for t in _CONTRAS])
        if rama == "otra_accion" and self.tactica is None and self.tecnica is None:
            return Paso(_t("tkd.q_otra_accion"),
                        [(_r(t), f"T:{t}") for t in _DETRAS] + [("Clinch", "K:Clinch")])
        if rama == "bloqueo" and self.tecnica is None:
            return Paso(_t("tkd.q_bloqueo"),
                        [(_r(n), f"K:{n}") for n in _DEFENSAS["Block"]])
        if rama == "parada":
            if self.parada is None:
                opciones = [(_t("tkd.solo_parada") if i == 0 else p, f"P:{p}")
                            for i, p in enumerate(_PARADAS)]
                return Paso(_t("tkd.q_parada"), opciones)
            if "Gam-jeom" in self.parada and self.acto is None:
                return Paso(_t("tkd.q_acto"), [(a, f"A:{a}") for a in _ACTOS])
            return None
        if rama == "no_ident" and self.motivo is None:
            return Paso(_t("tkd.q_motivo"), list(MOTIVOS))

        if self.tactica in _CON_CADENA and self.tecnica is None:
            if self.familia is None:
                return Paso(_t("tkd.q_familia"),
                            [(_r(nombre), f"F:{nombre}") for nombre, _ in _FAMILIAS])
            tecnicas = dict(_FAMILIAS)[self.familia]
            return Paso(_t("tkd.q_tecnica"), [(n, f"K:{n}") for n in tecnicas])

        if self.tecnica:
            dims = _META[self.tecnica][2]
            if "Stance" in dims and self.pierna is None:
                return Paso(_t("tkd.q_pierna"),
                            [(_r(p), f"L:{p}") for p in dims["Stance"]])
            if "Sidedness" in dims and self.lado is None:
                return Paso(_t("tkd.q_lado"),
                            [(_r(l), f"S:{l}") for l in dims["Sidedness"]])
            if "Limb" in dims and self.limbo is None:
                return Paso(_t("tkd.q_limbo"),
                            [(_r(m), f"M:{m}") for m in dims["Limb"]])
            zonas = list(dims.get("Target", []))
            if len(zonas) > 1 and self.zona is None:
                return Paso(_t("tkd.q_zona"), [(_r(z), f"Z:{z}") for z in zonas])
            if self.zona == SIN_ZONA and self.final is None:
                self.final = "NoScore"
            if self.tactica == "Block" and self.final is None:
                return Paso(_t("tkd.q_final"),
                            [(_t("tkd.r_sin_sancion"), "R:NoScore"),
                             (_t("tkd.r_gam"), "R:Foul")])
            if (_META[self.tecnica][1] == "ATTACK" and self.final is None
                    and _REGLAS_DE.get(_META[self.tecnica][0])):
                puntos = _puntos(self.tecnica, self.zona)
                opciones = []
                if puntos:
                    opciones.append((_t("tkd.r_punto" if puntos == 1 else "tkd.r_puntos",
                                         n=puntos), "R:Score"))
                opciones += [(_t("tkd.r_no"), "R:NoScore"), (_t("tkd.r_gam"), "R:Foul")]
                return Paso(_t("tkd.q_final"), opciones)
            if self.final == "Foul" and self.acto is None:
                return Paso(_t("tkd.q_acto"), [(a, f"A:{a}") for a in _ACTOS])
        return None

    def profundidad(self) -> tuple[int, int]:
        if self._ruta[:1] == ["parada"]:
            previstos = 3 if (self.parada and "Gam-jeom" in self.parada) else 2
        elif self._ruta[:1] == ["no_ident"]:
            previstos = 2
        elif self.tactica in _CON_CADENA or self._ruta[:1] == ["contra"]:
            previstos = 3
            previstos += int(self._ruta[:1] in (["contra"], ["otra_accion"]))
            if self.tecnica:
                dims = _META[self.tecnica][2]
                if self.familia and len(dict(_FAMILIAS)[self.familia]) == 1:
                    previstos -= 1
                previstos += int("Stance" in dims) + int("Sidedness" in dims)
                previstos += int(len(dims.get("Target", [])) > 1)
                previstos += int("Limb" in dims)
                previstos += int(_META[self.tecnica][1] == "ATTACK" and self.zona != SIN_ZONA
                                 and bool(_REGLAS_DE.get(_META[self.tecnica][0])))
                previstos += int(self.final == "Foul")
            else:
                previstos += 4
        elif self.tecnica:
            dims = _META[self.tecnica][2]
            previstos = 1 + int("Stance" in dims) + int("Sidedness" in dims)
            previstos += int("Limb" in dims)
            previstos += int(self._ruta[:1] in (["bloqueo"], ["otra_accion"]))
            previstos += int(self.tactica == "Block")
            previstos += int(self.final == "Foul")
        elif self._ruta[:1] == ["bloqueo"]:
            previstos = 4
        elif not self._ruta:
            previstos = 7
        else:
            previstos = 2
        return min(len(self._ruta) + 1, previstos), previstos

    def elegir(self, clave: str) -> None:
        paso = self.paso_actual()
        if paso is not None:
            for etiqueta, k in paso.opciones:
                if k == clave:
                    self._elegido.append(etiqueta)
                    break
        self._ruta.append(clave)
        if clave.startswith("T:"):
            self.tactica = clave[2:]
        elif clave.startswith("D:"):
            self.tactica = clave[2:]
            if self.tactica in _DEFENSAS:
                self.tecnica = _DEFENSAS[self.tactica][0]
                self._zona_unica()
        elif clave == "bloqueo":
            self.tactica = "Block"
        elif clave.startswith("F:"):
            self.familia = clave[2:]
            tecnicas = dict(_FAMILIAS)[self.familia]
            if len(tecnicas) == 1:
                self.tecnica = tecnicas[0]
                self._zona_unica()
        elif clave.startswith("K:"):
            self.tecnica = clave[2:]
            self._zona_unica()
        elif clave.startswith("L:"):
            self.pierna = clave[2:]
        elif clave.startswith("S:"):
            self.lado = clave[2:]
        elif clave.startswith("Z:"):
            self.zona = clave[2:]
        elif clave.startswith("M:"):
            self.limbo = clave[2:]
        elif clave.startswith("R:"):
            self.final = clave[2:]
        elif clave.startswith("A:"):
            self.acto = clave[2:]
        elif clave.startswith("P:"):
            self.parada = clave[2:]
            self.tecnica = clave[2:]
        elif clave == "no_ident":
            self.tecnica = "Unidentifiable"
        elif clave.startswith("Mot:"):
            self.motivo = clave[4:]

    def _zona_unica(self) -> None:
        zonas = list(_META[self.tecnica][2].get("Target", []))
        if len(zonas) == 1:
            self.zona = zonas[0]

    def retroceder(self) -> bool:
        if not self._ruta:
            return False
        fuera = self._ruta.pop()
        if self._elegido:
            self._elegido.pop()
        if fuera.startswith("T:"):
            self.tactica = None
        elif fuera.startswith("D:"):
            self.tactica = self.tecnica = self.zona = None
        elif fuera == "bloqueo":
            self.tactica = None
        elif fuera.startswith("F:"):
            self.familia = self.tecnica = self.zona = None
        elif fuera.startswith("K:"):
            self.tecnica = self.zona = None
        elif fuera.startswith("L:"):
            self.pierna = None
        elif fuera.startswith("S:"):
            self.lado = None
        elif fuera.startswith("Z:"):
            self.zona = None
            if fuera == "Z:None":
                self.final = None
        elif fuera.startswith("M:"):
            self.limbo = None
        elif fuera.startswith("R:"):
            self.final = None
        elif fuera.startswith("A:"):
            self.acto = None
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
        if self._ruta[:1] == ["no_ident"]:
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
        return self.acto

    @property
    def falta(self) -> bool:
        return self.final == "Foul"

    @property
    def falta_del_ataque(self) -> str:
        return self.acto or "" if self.falta else ""

    @property
    def puntuo(self) -> bool:
        return self.final == "Score"

    @property
    def guardia(self) -> str | None:
        return self.pierna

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
            if self.tactica == "Cut":
                categoria = "DEFENSE"
        partes = []
        if self.tactica:
            partes.append(f"Action: {self.tactica}")
        if self.pierna:
            partes.append(f"Stance: {self.pierna}")
        if self.lado:
            partes.append(f"Sidedness: {self.lado}")
        if self.zona:
            partes.append(f"Target: {self.zona}")
        if self.limbo:
            partes.append(f"Limb: {self.limbo}")
        if self.final:
            partes.append(f"Contact: {self.final}")
        if self.acto:
            partes.append(f"Sanction: {self.acto}")
        if self.motivo:
            partes.append(f"Reason: {self.motivo}")
        return self.tecnica, " | ".join(partes), categoria, grupo
