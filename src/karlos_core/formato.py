from __future__ import annotations

PRIMERO = "AKA"
SEGUNDO = "AO"
COMPETIDORES = (PRIMERO, SEGUNDO)


def rival(codigo: str) -> str:
    return SEGUNDO if codigo == PRIMERO else PRIMERO


ESQUEMA = "1.3"

def deporte_del_registro(datos: dict | None) -> str | None:
    from karlos_core import identidad

    datos = datos or {}
    deporte = str(datos.get("deporte") or "").strip()
    if deporte:
        return deporte
    programa = str(datos.get("programa") or "").strip()
    for prefijo, id in identidad.en_marcha().programas_de_un_deporte:
        if programa == prefijo or programa.startswith(prefijo + " "):
            return id
    return None

ANALISIS_SIN_DECIR = "complete"


def analisis_de(bout_info: dict | None) -> str:
    valor = str((bout_info or {}).get("analysis") or "")
    return valor if valor in ("time_motion", "technical_tactical", "complete") else ANALISIS_SIN_DECIR

PREFIJO_PREGUNTA = "q:"
