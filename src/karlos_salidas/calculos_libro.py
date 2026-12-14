from karlos_core.models.fases import STOPPAGE
from karlos_core.formato import COMPETIDORES


def _fundir(tramos) -> list[tuple[int, int]]:
    orden = sorted((min(a, b), max(a, b)) for a, b in tramos)
    fundidos: list[list[int]] = []
    for ini, fin in orden:
        if fundidos and ini <= fundidos[-1][1]:
            fundidos[-1][1] = max(fundidos[-1][1], fin)
        else:
            fundidos.append([ini, fin])
    return [(a, b) for a, b in fundidos]


def _juego_efectivo(anotaciones, fps: float, inicio, por_fases: bool = False) -> dict:
    base = int(inicio) if inicio is not None else (
        min((a.f_start for a in anotaciones), default=0))
    fps = fps or 30.0
    crudas: dict[str, list[tuple[int, int]]] = {}
    for a in anotaciones:
        if a.category == "REFEREE STOP":
            crudas.setdefault(a.athlete or "", []).append(
                (int(a.f_start), int(a.f_end)))
        elif por_fases and a.category == "PHASE" and a.technique == STOPPAGE:
            crudas.setdefault(a.athlete or "", []).append(
                (int(a.f_start), int(a.f_end) + 1))
    paradas = {at: _fundir(tramos) for at, tramos in crudas.items()}

    salida = {}
    for a in anotaciones:
        hasta = max(base, int(a.f_start))
        parado = sum(
            max(0, min(fin_p, hasta) - max(ini_p, base))
            for ini_p, fin_p in paradas.get(a.athlete or "", []))
        salida[id(a)] = max(0.0, (hasta - base - parado) / fps)
    return salida


def _marcador(anotaciones) -> dict:
    from karlos_core import catalogo
    valor_de = catalogo.activo().reglamento.puntos
    a_, b_ = COMPETIDORES
    puntos = {a_: 0, b_: 0}
    salida = {}
    for a in anotaciones:
        salida[id(a)] = (puntos[a_], puntos[b_])
        valor = valor_de(a.score)
        if valor and a.athlete in puntos:
            puntos[a.athlete] += valor
    return salida


def _sanciones(anotaciones, es) -> dict:
    a_, b_ = COMPETIDORES
    cuenta = {a_: 0, b_: 0}
    salida = {}
    for a in anotaciones:
        salida[id(a)] = (cuenta[a_], cuenta[b_])
        if es(a) and a.athlete in cuenta:
            cuenta[a.athlete] += 1
    return salida


def _nivel(a) -> str:
    nivel = a.level or ""
    if " | " not in nivel:
        return nivel
    from karlos_core.utils.merge_utils import parse_combined_level
    partes = parse_combined_level(nivel)
    return partes.get("level") or partes.get("limb") or ""
