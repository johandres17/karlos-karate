from __future__ import annotations

PRIMERO = "AKA"
SEGUNDO = "AO"
COMPETIDORES = (PRIMERO, SEGUNDO)


def rival(codigo: str) -> str:
    return SEGUNDO if codigo == PRIMERO else PRIMERO


ESQUEMA = "1.2"

ANALISIS_SIN_DECIR = "complete"


def analisis_de(bout_info: dict | None) -> str:
    valor = str((bout_info or {}).get("analysis") or "")
    return valor if valor in ("time_motion", "technical_tactical", "complete") else ANALISIS_SIN_DECIR

PREFIJO_PREGUNTA = "q:"
