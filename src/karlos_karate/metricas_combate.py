from __future__ import annotations

from dataclasses import dataclass, field

from karlos_core import catalogo

ATAQUE, DEFENSA, TACTICA = "ATTACK", "DEFENSE", "TACTICS"
MANO, PIERNA, SUELO = "HAND TECHNIQUES", "FOOT TECHNIQUES", "SWEEPS & TAKEDOWNS"


def _puntos(a) -> int:
    return catalogo.paquete("karate").reglamento.puntos(getattr(a, "score", "") or "")


def _es(a, categoria) -> bool:
    return getattr(a, "category", "") == categoria


@dataclass
class Proporcion:
    parte: int = 0
    total: int = 0

    @property
    def pct(self) -> float:
        return 100.0 * self.parte / self.total if self.total else 0.0

    @property
    def fiable(self) -> bool:
        return self.total >= 10

    def __str__(self) -> str:
        return f"{self.parte}/{self.total}"


@dataclass
class Eficacia:
    ataques: Proporcion = field(default_factory=Proporcion)
    puntos: int = 0
    puntos_encajados: int = 0
    ataques_rival: Proporcion = field(default_factory=Proporcion)

    @property
    def ea(self) -> float:
        return self.ataques.pct

    @property
    def eo(self) -> float:
        return 100.0 - self.ataques_rival.pct

    @property
    def sk(self) -> int:
        return self.puntos - self.puntos_encajados


@dataclass
class Tramo:
    ataques: int = 0
    puntos: int = 0
    mano: int = 0
    pierna: int = 0
    suelo: int = 0
    fintas: int = 0
    defensas: int = 0

    @property
    def pct_pierna(self) -> float:
        return 100.0 * self.pierna / self.ataques if self.ataques else 0.0


def ganador(anotaciones) -> tuple[str, int, int]:
    puntos = {"AKA": 0, "AO": 0}
    for a in anotaciones:
        if getattr(a, "athlete", "") in puntos:
            puntos[a.athlete] += _puntos(a)
    if puntos["AKA"] > puntos["AO"]:
        return "AKA", puntos["AKA"], puntos["AO"]
    if puntos["AO"] > puntos["AKA"]:
        return "AO", puntos["AKA"], puntos["AO"]
    return "", puntos["AKA"], puntos["AO"]


def momento_decisivo(anotaciones, quien_gana: str):
    if not quien_gana:
        return None
    puntos = {"AKA": 0, "AO": 0}
    rival = "AO" if quien_gana == "AKA" else "AKA"
    ultimo_sin_mando = None
    for a in sorted(anotaciones, key=lambda x: int(x.f_start)):
        if puntos[quien_gana] <= puntos[rival]:
            ultimo_sin_mando = int(a.f_start)
        if getattr(a, "athlete", "") in puntos:
            puntos[a.athlete] += _puntos(a)
    return ultimo_sin_mando


def eficacia(anotaciones, atleta: str) -> Eficacia:
    rival = "AO" if atleta == "AKA" else "AKA"
    e = Eficacia()
    for a in anotaciones:
        if not _es(a, ATAQUE):
            continue
        quien = getattr(a, "athlete", "")
        acerto = bool(_puntos(a))
        if quien == atleta:
            e.ataques.total += 1
            e.ataques.parte += acerto
            e.puntos += _puntos(a)
        elif quien == rival:
            e.ataques_rival.total += 1
            e.ataques_rival.parte += acerto
            e.puntos_encajados += _puntos(a)
    return e


def por_clase(anotaciones, atleta: str) -> dict:
    salida = {"mano": Proporcion(), "pierna": Proporcion(),
              "suelo": Proporcion(), "combinacion": Proporcion()}
    for a in anotaciones:
        if not _es(a, ATAQUE) or getattr(a, "athlete", "") != atleta:
            continue
        acerto = bool(_puntos(a))
        extra = getattr(a, "sport_specific_data", None) or {}
        encadenado = str(extra.get("combo", "")) not in ("", "1")
        clave = {MANO: "mano", PIERNA: "pierna", SUELO: "suelo"}.get(
            getattr(a, "subcategory", ""))
        if clave:
            salida[clave].total += 1
            salida[clave].parte += acerto
        if encadenado:
            salida["combinacion"].total += 1
            salida["combinacion"].parte += acerto
    return salida


def tramo(anotaciones, atleta: str, dentro) -> Tramo:
    t = Tramo()
    for a in anotaciones:
        if getattr(a, "athlete", "") != atleta or not dentro(a):
            continue
        if _es(a, ATAQUE):
            t.ataques += 1
            t.puntos += _puntos(a)
            sub = getattr(a, "subcategory", "")
            t.mano += sub == MANO
            t.pierna += sub == PIERNA
            t.suelo += sub == SUELO
        elif _es(a, DEFENSA):
            t.defensas += 1
        elif getattr(a, "technique", "") == "Feint":
            t.fintas += 1
    return t


def fintas(anotaciones, atleta: str, fps: float, ventana_s: float = 1.5) -> dict:
    rival = "AO" if atleta == "AKA" else "AKA"
    orden = sorted(anotaciones, key=lambda x: int(x.f_start))
    mias = [a for a in orden
            if getattr(a, "technique", "") == "Feint"
            and getattr(a, "athlete", "") == atleta]
    respondidas = sum(
        1 for a in orden
        if _es(a, DEFENSA) and getattr(a, "athlete", "") == rival
        and (getattr(a, "sport_specific_data", None) or {}).get("vs") == "Feint")

    con, sin = Proporcion(), Proporcion()
    for i, a in enumerate(orden):
        if not _es(a, ATAQUE) or getattr(a, "athlete", "") != atleta:
            continue
        primado = False
        for b in reversed(orden[:i]):
            if not fps or (a.f_start - b.f_start) / fps > ventana_s:
                break
            if getattr(b, "athlete", "") != atleta:
                continue
            if getattr(b, "technique", "") == "Feint":
                primado = True
            break
        destino = con if primado else sin
        destino.total += 1
        destino.parte += bool(_puntos(a))
    return {"lanzadas": len(mias), "respondidas": respondidas,
            "con_finta": con, "sin_finta": sin}


def sanciones_por_marcador(anotaciones, atleta: str) -> dict:
    salida = {"ganando": 0, "empatado": 0, "perdiendo": 0}
    puntos = {"AKA": 0, "AO": 0}
    rival = "AO" if atleta == "AKA" else "AKA"
    for a in sorted(anotaciones, key=lambda x: int(x.f_start)):
        if getattr(a, "athlete", "") == atleta:
            extra = getattr(a, "sport_specific_data", None) or {}
            if extra.get("sanction") or _es(a, "PENALTY"):
                d = puntos[atleta] - puntos[rival]
                clave = "ganando" if d > 0 else "perdiendo" if d < 0 else "empatado"
                salida[clave] += 1
        if getattr(a, "athlete", "") in puntos:
            puntos[a.athlete] += _puntos(a)
    return salida
