from __future__ import annotations

from dataclasses import dataclass, field

from karlos_boxing.boxing_config import SPORT_CONFIG
from karlos_core.models.no_identificable import MOTIVOS
from karlos_core.utils.i18n import I18n


def _t(clave: str, **kw) -> str:
    return I18n().t(clave, **kw)


@dataclass(frozen=True)
class Paso:
    pregunta: str
    opciones: list[tuple[str, str]]
    grupos: tuple[tuple[int, str], ...] = ()


_ROTULOS = {
    "Attack": "box.t_ataque",
    "Counterattack": "box.t_contra",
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
_GOLPES = _del_grupo("PUNCHES")
_DEFENSAS = _del_grupo("BLOCKS & PARRIES") + _del_grupo("EVASIONS & FOOTWORK")
_FALTAS = _del_grupo("FOULS")
_ZONAS = list(SPORT_CONFIG["levels"])
_LIMBOS = list(_META["Feint"][2]["Limb"])
_PARADAS = [p["name"] for p in SPORT_CONFIG["referee_stop_types"]]
_FINALES = list(SPORT_CONFIG["scoring"])
_TACTICAS = ["Attack", "Counterattack"]


def _final_legible(codigo: str) -> str:
    return codigo.capitalize()


@dataclass
class ArbolBoxeo:
    tactica: str | None = None
    tecnica: str | None = None
    zona: str | None = None
    limbo: str | None = None
    final: str | None = None
    parada: str | None = None
    motivo: str | None = None
    _ruta: list[str] = field(default_factory=list)
    _elegido: list[str] = field(default_factory=list)

    def copiar(self) -> "ArbolBoxeo":
        return ArbolBoxeo(
            tactica=self.tactica, tecnica=self.tecnica, zona=self.zona,
            limbo=self.limbo, final=self.final, parada=self.parada,
            motivo=self.motivo, _ruta=list(self._ruta), _elegido=list(self._elegido))

    def paso_actual(self) -> Paso | None:
        ruta = self._ruta

        if not ruta:
            opciones = [(_r(t), f"T:{t}") for t in _TACTICAS]
            opciones += [(d, f"K:{d}") for d in _DEFENSAS]
            opciones.append(("Feint", "K:Feint"))
            opciones.append((_t("box.otra"), "otra"))
            opciones.append((_t("box.no_ident"), "no_ident"))
            return Paso(_t("box.q_accion"), opciones,
                        ((0, _t("box.g_ataca")), (2, _t("box.g_defiende")),
                         (7, _t("box.g_otra"))))

        rama = ruta[0]
        if rama == "otra":
            if len(ruta) == 1:
                return Paso(_t("box.q_otra"),
                            [("Clinch", "K:Clinch"), (_t("box.falta"), "falta"),
                             (_t("box.arbitro"), "parada")])
            sub = ruta[1]
            if sub == "falta" and self.tecnica is None:
                return Paso(_t("box.q_falta"), [(f, f"K:{f}") for f in _FALTAS])
            if sub == "parada" and self.parada is None:
                return Paso(_t("box.q_parada"), [(p, f"P:{p}") for p in _PARADAS])
            return None
        if rama == "no_ident" and self.motivo is None:
            return Paso(_t("box.q_motivo"), list(MOTIVOS))

        if self.tactica in _TACTICAS:
            if self.tecnica is None:
                return Paso(_t("box.q_golpe"), [(g, f"K:{g}") for g in _GOLPES])
            if self.zona is None:
                return Paso(_t("box.q_zona"), [(z, f"Z:{z}") for z in _ZONAS])
            if self.final is None:
                return Paso(_t("box.q_final"),
                            [(_final_legible(c), f"R:{c}") for c in _FINALES])
            return None
        if self.tecnica == "Feint" and self.limbo is None:
            return Paso(_t("box.q_limbo"), [(m, f"M:{m}") for m in _LIMBOS])
        return None

    def profundidad(self) -> tuple[int, int]:
        ruta = self._ruta
        if not ruta:
            previstos = 4
        elif self.tactica in _TACTICAS:
            previstos = 4
        elif ruta[:1] == ["otra"]:
            sub = ruta[1:2]
            previstos = 3 if sub in (["falta"], ["parada"]) else 2
        elif ruta[:1] == ["no_ident"]:
            previstos = 2
        elif self.tecnica == "Feint":
            previstos = 2
        else:
            previstos = 1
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
        elif clave.startswith("K:"):
            self.tecnica = clave[2:]
        elif clave.startswith("Z:"):
            self.zona = clave[2:]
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
        if fuera.startswith("T:"):
            self.tactica = None
        elif fuera.startswith("K:"):
            self.tecnica = None
        elif fuera.startswith("Z:"):
            self.zona = None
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
        ruta = self._ruta
        if ruta[:1] == ["no_ident"]:
            return self.motivo is not None
        return self.tecnica is not None and self.paso_actual() is None

    @property
    def no_identificable(self) -> bool:
        ruta = self._ruta
        return ruta[:1] == ["no_ident"]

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
        return None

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
        if self.zona:
            partes.append(f"Target: {self.zona}")
        if self.limbo:
            partes.append(f"Limb: {self.limbo}")
        if self.final:
            partes.append(f"Contact: {_final_legible(self.final)}")
        if self.motivo:
            partes.append(f"Reason: {self.motivo}")
        return self.tecnica, " | ".join(partes), categoria, grupo
