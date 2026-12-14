from __future__ import annotations

from karlos_core.models.no_identificable import MOTIVOS
from karlos_core.utils.i18n import I18n


def _t(clave: str) -> str:
    return I18n().t(clave)

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Paso:
    pregunta: str
    opciones: list[tuple[str, str]]
    grupos: tuple[tuple[int, str], ...] = ()


_META = {
    "Tsuki":        ("HAND TECHNIQUES", "ATTACK", True, True, True),
    "Uraken":       ("HAND TECHNIQUES", "ATTACK", True, True, True),
    "Other Punch":  ("HAND TECHNIQUES", "ATTACK", True, True, True),
    "Mawashi Geri": ("FOOT TECHNIQUES", "ATTACK", True, True, True),
    "Ura Mawashi":  ("FOOT TECHNIQUES", "ATTACK", True, True, True),
    "Mae Geri":     ("FOOT TECHNIQUES", "ATTACK", True, True, True),
    "Yoko Geri":    ("FOOT TECHNIQUES", "ATTACK", True, True, True),
    "Ushiro Geri":  ("FOOT TECHNIQUES", "ATTACK", False, True, True),
    "Other Kick":   ("FOOT TECHNIQUES", "ATTACK", True, True, True),
    "Ashi-barai":   ("SWEEPS & TAKEDOWNS", "ATTACK", False, False, True),
    "Takedown":     ("SWEEPS & TAKEDOWNS", "ATTACK", False, False, False),
    "Hand Block":   ("BLOCKS & EVASIONS", "DEFENSE", False, False, False),
    "Dodge":        ("BLOCKS & EVASIONS", "DEFENSE", False, False, False),
    "Feint":        ("TACTICS", "TACTICS", False, False, False),
    _t("tree.clinch"):       ("TACTICS", "TACTICS", False, False, False),
    "Unidentifiable": ("UNIDENTIFIED", "UNIDENTIFIED", False, False, False),
    "Referee":      ("MATCH STATES", "REFEREE STOP", False, False, False),
    "VR":           ("MATCH STATES", "REFEREE STOP", False, False, False),
    "Injury":       ("MATCH STATES", "REFEREE STOP", False, False, False),
}

_ATAQUES = [
    ("Gyaku Tsuki", "Tsuki|Rear"),
    ("Kizami Tsuki", "Tsuki|Lead"),
    ("Uraken", "Uraken|Rear"),
    ("Kizami Mawashi", "Mawashi Geri|Lead"),
    ("Mawashi Geri", "Mawashi Geri|Rear"),
    ("Kizami Ura Mawashi", "Ura Mawashi|Lead"),
    ("Ura Mawashi", "Ura Mawashi|Rear"),
    ("Ashi-barai", "Ashi-barai|"),
    (_t("tree.otra"), "otras"),
]
_ATAQUES_GRUPOS = ((0, _t("tree.g_puno")), (3, _t("tree.g_pierna")), (7, _t("tree.g_suelo")))

_OTRAS_RESUELTAS = [
    ("Kizami Mae Geri", "Mae Geri|Lead"),
    ("Mae Geri", "Mae Geri|Rear"),
    ("Kizami Yoko Geri", "Yoko Geri|Lead"),
    ("Yoko Geri", "Yoko Geri|Rear"),
    ("Ushiro Geri (turn)", "Ushiro Geri|Rear"),
    ("Kizami Uraken", "Uraken|Lead"),
    (_t("tree.otro_puno"), "Other Punch|Rear"),
    (_t("tree.otra_pat"), "Other Kick|Rear"),
    (_t("tree.proyeccion"), "Takedown|"),
]


_PARADAS = [(_t("tree.p_decision"), "Referee"), (_t("tree.p_video"), "VR"),
            (_t("tree.p_lesion"), "Injury")]

_MOTIVOS = MOTIVOS

_FALTAS = [
    (_t("tree.f_jogai"), "F:Jogai"),
    (_t("tree.f_pasiv"), "F:Passivity"),
    (_t("tree.f_evitar"), "F:Avoiding"),
    (_t("tree.f_agarre"), "F:Clinching"),
    (_t("tree.f_mubobi"), "F:Mubobi"),
    (_t("tree.f_exagera"), "F:Exaggerating"),
    (_t("tree.f_simula"), "F:Feigning"),
    (_t("tree.f_conducta"), "F:Conduct"),
]
_FALTAS_GRUPOS = ((0, _t("tree.g_combate")), (5, _t("tree.g_simula")), (7, _t("tree.g_otras")))

_SOLO_NIVEL = [(_t("tree.jodan"), "|Jodan"), (_t("tree.chudan"), "|Chudan")]

_RESULTADO = [
    (_t("tree.no_puntuo"), "Res:NoScore"),
    (_t("tree.puntuo"), "Res:Score"),
    (_t("tree.sancionada"), "Res:Foul"),
]

_RESULTADO_SUELO = [
    (_t("tree.no_derribo"), "Res:Miss"),
    (_t("tree.derribo"), "Res:Down"),
    (_t("tree.sancionada"), "Res:Foul"),
]

_SANCION_ATAQUE = [
    (_t("tree.s_contacto"), "S:Contact"),
    (_t("tree.s_zona"), "S:Target"),
    (_t("tree.s_garganta"), "S:Throat"),
    (_t("tree.s_mano"), "S:OpenHand"),
    (_t("tree.s_proyec"), "S:Throw"),
]

_CONTEXTO = [
    (_t("tree.directo"), "Act:Direct"),
    (_t("tree.contra"), "Act:Counter"),
    (_t("tree.anticipa"), "Act:Anticipation"),
    (_t("tree.combina"), "Act:Combination"),
]


@dataclass
class ArbolGuiado:
    tecnica: str | None = None
    guardia: str | None = None
    nivel: str | None = None
    limbo: str | None = None
    contexto: str | None = None
    resultado_ataque: str | None = None
    falta_tipo: str | None = None
    motivo: str | None = None
    _ruta: list[str] = field(default_factory=list)
    _elegido: list[str] = field(default_factory=list)

    def copiar(self) -> "ArbolGuiado":
        return ArbolGuiado(self.tecnica, self.guardia, self.nivel,
                           self.limbo, self.contexto, self.resultado_ataque,
                           self.falta_tipo, self.motivo,
                           list(self._ruta), list(self._elegido))

    def paso_actual(self) -> Paso | None:
        if not self._ruta:
            return Paso(_t("tree.q_accion"), [
                (_t("tree.finta_sup"), "finta_sup"),
                (_t("tree.finta_inf"), "finta_inf"),
                (_t("tree.ataque"), "ataque"),
                (_t("tree.esquiva"), "Dodge"),
                (_t("tree.bloqueo"), "Hand Block"),
                (_t("tree.clinch"), _t("tree.clinch")),
                (_t("tree.parada"), "parada"),
                (_t("tree.falta"), "falta"),
                (_t("tree.descartar"), "descartar"),
                (_t("tree.no_ident"), "no_ident"),
            ], ((0, _t("tree.g_ataca")), (3, _t("tree.g_defiende")), (6, _t("tree.g_arbitro"))))

        rama = self._ruta[0]
        if rama == "ataque" and self.tecnica is None:
            if self._ruta[-1] == "otras":
                return Paso(_t("tree.q_cual"), list(_OTRAS_RESUELTAS))
            return Paso(_t("tree.q_tecnica"), list(_ATAQUES), _ATAQUES_GRUPOS)
        if rama == "parada" and self.tecnica is None:
            return Paso(_t("tree.q_parada"), list(_PARADAS))
        if rama == "falta" and self.falta_tipo is None:
            return Paso(_t("tree.q_falta"), list(_FALTAS), _FALTAS_GRUPOS)
        if rama == "no_ident" and self.motivo is None:
            return Paso(_t("tree.q_motivo"), list(_MOTIVOS))

        if self.resultado_ataque == "Foul" and self.falta_tipo is None:
            return Paso(_t("tree.q_sancion"), list(_SANCION_ATAQUE))

        if self.tecnica and self.necesita_guardia_o_nivel():
            return Paso(_t("tree.q_nivel"), list(_SOLO_NIVEL))

        if self.tecnica and _META[self.tecnica][4] and self.contexto is None:
            return Paso(_t("tree.q_contexto"), list(_CONTEXTO))

        if (self.tecnica and _META[self.tecnica][1] == "ATTACK"
                and self.resultado_ataque is None):
            suelo = _META[self.tecnica][0] == "SWEEPS & TAKEDOWNS"
            return Paso(_t("tree.q_final"),
                        list(_RESULTADO_SUELO if suelo else _RESULTADO))
        return None

    def necesita_guardia_o_nivel(self) -> bool:
        if not self.tecnica:
            return False
        return _META[self.tecnica][3] and self.nivel is None

    @property
    def descartada(self) -> bool:
        return self._ruta[:1] == ["descartar"]

    @property
    def completa(self) -> bool:
        if self._ruta[:1] == ["falta"]:
            return self.falta_tipo is not None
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
        return self._ruta[:1] == ["falta"]

    def profundidad(self) -> tuple[int, int]:
        if self._ruta[:1] == ["ataque"]:
            previstos = 2
            if "otras" in self._ruta:
                previstos += 1
            if self.tecnica:
                meta = _META[self.tecnica]
                previstos += int(meta[2] or meta[3])
                previstos += int(meta[4])
            else:
                previstos += 2
        elif self._ruta[:1] in (["parada"], ["no_ident"]):
            previstos = 2
        else:
            previstos = 1
        return min(len(self._ruta) + 1, previstos), previstos

    @property
    def puntuo(self) -> bool:
        return self.resultado_ataque == "Score"

    @property
    def falta(self) -> bool:
        return self.resultado_ataque == "Foul"

    @property
    def falta_del_ataque(self) -> str:
        return self.falta_tipo or "" if self.falta else ""

    def respuestas(self) -> list[str]:
        return list(self._elegido)

    def elegir(self, clave: str) -> None:
        paso = self.paso_actual()
        if paso is not None:
            for etiqueta, k in paso.opciones:
                if k == clave:
                    self._elegido.append(etiqueta)
                    break
        self._ruta.append(clave)
        if clave == "no_ident":
            self.tecnica = "Unidentifiable"
        elif clave.startswith("Mot:"):
            self.motivo = clave[4:]
        elif clave == "finta_sup":
            self.tecnica, self.limbo = "Feint", "Upper Limb"
        elif clave == "finta_inf":
            self.tecnica, self.limbo = "Feint", "Lower Limb"
        elif "|" in clave and clave.split("|", 1)[0] in _META:
            base, guardia = clave.split("|", 1)
            self.tecnica = base
            self.guardia = guardia or None
        elif clave in _META:
            self.tecnica = clave
        elif clave.startswith(("F:", "S:")):
            self.falta_tipo = clave[2:]
        elif clave.startswith("Res:"):
            self.resultado_ataque = clave[4:]
        elif clave.startswith("Act:"):
            self.contexto = clave[4:]
        elif "|" in clave:
            guardia, nivel = clave.split("|", 1)
            if guardia:
                self.guardia = guardia
            self.nivel = nivel

    def retroceder(self) -> bool:
        if not self._ruta:
            return False
        fuera = self._ruta.pop()
        if self._elegido:
            self._elegido.pop()
        if fuera == "no_ident":
            self.tecnica = None
        elif fuera.startswith("Mot:"):
            self.motivo = None
        elif fuera in ("finta_sup", "finta_inf"):
            self.tecnica = self.limbo = None
        elif "|" in fuera and fuera.split("|", 1)[0] in _META:
            self.tecnica = None
            self.guardia = None
        elif fuera in _META:
            self.tecnica = None
        elif fuera.startswith(("F:", "S:")):
            self.falta_tipo = None
        elif fuera.startswith("Res:"):
            self.resultado_ataque = None
        elif fuera.startswith("Act:"):
            self.contexto = None
        elif "|" in fuera:
            guardia, _ = fuera.split("|", 1)
            if guardia:
                self.guardia = None
            self.nivel = None
        return True

    def resultado(self) -> tuple[str, str, str, str]:
        if not self.tecnica:
            raise ValueError("el recorrido no ha llegado a ninguna tecnica")
        grupo, categoria, _, _, _ = _META[self.tecnica]
        partes = []
        if self.guardia:
            partes.append(f"Stance: {self.guardia}")
        if self.nivel:
            partes.append(f"Level: {self.nivel}")
        if self.limbo:
            partes.append(f"Limb: {self.limbo}")
        if self.contexto:
            partes.append(f"Action: {self.contexto}")
        if self.resultado_ataque:
            partes.append(f"Contact: {self.resultado_ataque}")
        if self.falta_tipo:
            partes.append(f"Sanction: {self.falta_tipo}")
        if self.motivo:
            partes.append(f"Reason: {self.motivo}")
        return self.tecnica, " | ".join(partes), categoria, grupo
