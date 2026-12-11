from __future__ import annotations

from dataclasses import dataclass, field

from karlos_core.models.no_identificable import MOTIVOS
from karlos_core.utils.i18n import I18n
from karlos_libre import protocolo as pr


def _t(clave: str, **kw) -> str:
    return I18n().t(clave, **kw)


@dataclass(frozen=True)
class Paso:
    pregunta: str
    opciones: list[tuple[str, str]]
    grupos: tuple[tuple[int, str], ...] = ()


def clave_de(nivel_id: str, opcion_id: str) -> str:
    return f"{nivel_id}={opcion_id}"


def primer_paso(p: dict) -> Paso:
    nivel = p["levels"][0]
    opciones = [(o["label"], clave_de(nivel["id"], o["id"])) for o in nivel["options"]]
    if p.get("stops"):
        opciones.append((_t("studio.parada"), "parada"))
    opciones += [(_t("studio.descartar"), "descartar"), (_t("studio.no_ident"), "no_ident")]
    return Paso(nivel["question"], opciones)


def paso_de_nivel(p: dict, indice: int) -> Paso:
    if indice == 0:
        return primer_paso(p)
    nivel = p["levels"][indice]
    return Paso(nivel["question"],
                [(o["label"], clave_de(nivel["id"], o["id"])) for o in nivel["options"]])


@dataclass
class ArbolLibre:
    protocolo: dict
    elegidas: dict[str, str] = field(default_factory=dict)
    parada: str | None = None
    motivo: str | None = None
    _ruta: list[str] = field(default_factory=list)
    _elegido: list[str] = field(default_factory=list)

    def copiar(self) -> "ArbolLibre":
        return ArbolLibre(self.protocolo, dict(self.elegidas), self.parada, self.motivo,
                          list(self._ruta), list(self._elegido))

    @property
    def _niveles(self) -> list[dict]:
        return self.protocolo["levels"]

    def _rama(self) -> str:
        return self._ruta[0] if self._ruta else ""

    def _se_pregunta(self, indice: int) -> bool:
        cuando = self._niveles[indice].get("when")
        if not cuando:
            return True
        return self.elegidas.get(cuando["level"]) in cuando["options"]

    def _siguiente(self) -> int | None:
        for i in range(1, len(self._niveles)):
            if self._niveles[i]["id"] in self.elegidas:
                continue
            if self._se_pregunta(i):
                return i
        return None

    def paso_actual(self) -> Paso | None:
        if not self._ruta:
            return primer_paso(self.protocolo)
        rama = self._rama()
        if rama == "parada":
            if self.parada is None:
                return Paso(_t("studio.q_parada"), [(s, f"P:{s}") for s in self.protocolo["stops"]])
            return None
        if rama == "no_ident":
            return Paso(_t("studio.q_motivo"), list(MOTIVOS)) if self.motivo is None else None
        if rama == "descartar":
            return None
        siguiente = self._siguiente()
        return None if siguiente is None else paso_de_nivel(self.protocolo, siguiente)

    def _restantes_posibles(self) -> int:
        cuenta = 0
        for i in range(1, len(self._niveles)):
            if self._niveles[i]["id"] in self.elegidas:
                continue
            cuando = self._niveles[i].get("when")
            if cuando and cuando["level"] in self.elegidas and not self._se_pregunta(i):
                continue
            cuenta += 1
        return cuenta

    def profundidad(self) -> tuple[int, int]:
        rama = self._rama()
        if rama in ("parada", "no_ident"):
            previstos = 2
        elif rama == "descartar":
            previstos = 1
        else:
            previstos = max(len(self._ruta), 1) + self._restantes_posibles()
        return min(len(self._ruta) + 1, max(previstos, 1)), max(previstos, 1)

    def _opcion(self, nivel_id: str, opcion_id: str) -> dict | None:
        indice = pr.nivel_de(self.protocolo, nivel_id)
        if indice is None:
            return None
        return next((o for o in self._niveles[indice]["options"] if o["id"] == opcion_id), None)

    def elegir(self, clave: str) -> None:
        paso = self.paso_actual()
        if paso is not None:
            for etiqueta, k in paso.opciones:
                if k == clave:
                    self._elegido.append(etiqueta)
                    break
        self._ruta.append(clave)
        if clave.startswith("P:"):
            self.parada = clave[2:]
        elif clave.startswith("Mot:"):
            self.motivo = clave[4:]
        elif "=" in clave:
            nivel_id, opcion_id = clave.split("=", 1)
            self.elegidas[nivel_id] = opcion_id

    def retroceder(self) -> bool:
        if not self._ruta:
            return False
        fuera = self._ruta.pop()
        if self._elegido:
            self._elegido.pop()
        if fuera.startswith("P:"):
            self.parada = None
        elif fuera.startswith("Mot:"):
            self.motivo = None
        elif "=" in fuera:
            self.elegidas.pop(fuera.split("=", 1)[0], None)
        return True

    def respuestas(self) -> list[str]:
        return list(self._elegido)

    @property
    def descartada(self) -> bool:
        return self._rama() == "descartar"

    @property
    def no_identificable(self) -> bool:
        return self._rama() == "no_ident"

    @property
    def completa(self) -> bool:
        rama = self._rama()
        if rama == "no_ident":
            return self.motivo is not None
        if rama == "parada":
            return self.parada is not None
        if rama == "descartar" or not rama:
            return False
        return self.paso_actual() is None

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
    def guardia(self) -> str | None:
        return None

    @property
    def nivel(self) -> str | None:
        return None

    @property
    def tipo_de_parada(self) -> str:
        return self.parada or ""

    @property
    def codigo_de_puntuacion(self) -> str | None:
        donde = pr.nivel_de_puntos(self.protocolo)
        if donde is None:
            return None
        nivel_id = self._niveles[donde]["id"]
        if nivel_id not in self.elegidas:
            return None
        opcion = self._opcion(nivel_id, self.elegidas[nivel_id])
        return opcion["label"] if opcion else None

    def resultado(self) -> tuple[str, str, str, str]:
        rama = self._rama()
        if rama == "parada":
            if not self.parada:
                raise ValueError("el recorrido no ha llegado a ninguna parada")
            return self.parada, "", "REFEREE STOP", "REFEREE"
        if rama == "no_ident":
            return ("Unidentifiable", f"Reason: {self.motivo}" if self.motivo else "",
                    "UNIDENTIFIED", "UNIDENTIFIED")
        primero = self._niveles[0]["id"]
        if primero not in self.elegidas:
            raise ValueError("el recorrido no ha llegado a ninguna acción")
        accion = self._opcion(primero, self.elegidas[primero])
        categoria = pr.categoria_de(self.protocolo, accion["id"])
        partes = []
        for n in self._niveles[1:]:
            if n["id"] in self.elegidas:
                opcion = self._opcion(n["id"], self.elegidas[n["id"]])
                partes.append(f"{n['id']}: {opcion['label']}")
        return accion["label"], " | ".join(partes), categoria, categoria
