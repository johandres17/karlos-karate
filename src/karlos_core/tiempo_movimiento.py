from __future__ import annotations

from typing import Any, Iterable

from karlos_core.models.fases import ESTADOS, Fases, por_asaltos


def _ajustes() -> dict:
    from karlos_core import catalogo
    try:
        return catalogo.activo().tiempo_movimiento() or {}
    except Exception:
        return {}


def estados_activos() -> tuple[str, ...]:
    fases = tuple(str(e) for e in (_ajustes().get("phases") or ()) if e in ESTADOS)
    return fases or ESTADOS


def teclas_de_fase() -> dict[str, str]:
    return {str(i + 1): e for i, e in enumerate(estados_activos())}


def letras_de_fase() -> tuple[tuple[str, str], ...]:
    letras = [str(x) for x in (_ajustes().get("letters") or ())]
    return tuple(zip(letras, estados_activos()))


def tecla_de_retirar() -> str:
    return str(_ajustes().get("remove_key") or "Shift+C")


def resumen_de_teclas() -> str:
    return " · ".join(f"[{d}] {rotulo_de_fase(e)}" for d, e in sorted(teclas_de_fase().items()))


def fases_por_atleta() -> bool:
    return bool(_ajustes().get("phases_per_athlete", True))


def un_solo_asalto() -> bool:
    from karlos_core import catalogo
    try:
        return int(catalogo.activo().reglamento.asaltos) <= 1
    except Exception:
        return False


def asaltos_o_combate(asaltos: Any, desde: Any, hasta: Any) -> Any:
    if not un_solo_asalto() or desde is None or hasta is None or int(hasta) <= int(desde):
        return asaltos
    combate = [{"asalto": 1, "inicio": int(desde), "fin": int(hasta)}]

    def completo(lista: Any) -> bool:
        return any(isinstance(x, dict) and x.get("inicio") is not None
                   and x.get("fin") is not None for x in (lista or []))

    if isinstance(asaltos, dict):
        return {k: (v if completo(v) else combate) for k, v in asaltos.items()} or combate
    return asaltos if completo(asaltos) else combate


def nota_del_metodo(defecto: str) -> str:
    return str(_ajustes().get("method_note") or defecto)


def rotulo_de_fase(estado: str) -> str:
    nombre = (_ajustes().get("phase_labels") or {}).get(estado, estado)
    return str(nombre).replace("_", "-")

CATEGORIA_FASE = "PHASE"


def _nombre(estado: str) -> str:
    return rotulo_de_fase(estado)


def etiquetas_anotadas(filas: Iterable[Any]) -> list[str]:
    from karlos_core import catalogo
    from karlos_core.formato import COMPETIDORES
    filas = list(filas)
    return [catalogo.etiqueta(x) for x in COMPETIDORES
            if any(getattr(r, "athlete", "") == x and getattr(r, "category", "") != "REFEREE STOP"
                   for r in filas)]


def marcas_por_atleta(fases: Any) -> dict[str, list[dict[str, Any]]]:
    salida: dict[str, list[dict[str, Any]]] = {}
    for m in list(fases or []):
        if isinstance(m, dict):
            if m.get("fase") not in ESTADOS:
                continue
            atleta, marca = str(m.get("atleta", "") or ""), {"fotograma": int(m["fotograma"]), "fase": m["fase"]}
        elif getattr(m, "category", "") == CATEGORIA_FASE and getattr(m, "technique", "") in ESTADOS:
            atleta, marca = str(getattr(m, "athlete", "") or ""), {"fotograma": int(m.f_start), "fase": m.technique}
        else:
            continue
        salida.setdefault(atleta, []).append(marca)
    return salida


def atletas_con_fases(fases: Any, filas: Iterable[Any] = ()) -> list[str]:
    from karlos_core.formato import COMPETIDORES
    marcas = marcas_por_atleta(fases)
    filas = list(filas)
    salida = [c for c in COMPETIDORES
              if marcas.get(c) or any(getattr(r, "athlete", "") == c and getattr(r, "category", "")
                                      not in (CATEGORIA_FASE, "REFEREE STOP") for r in filas)]
    if marcas.get(""):
        salida.append("")
    return salida


def asaltos_de(asaltos: Any, atleta: str) -> list[dict[str, Any]]:
    if isinstance(asaltos, dict):
        return list(asaltos.get(atleta) or asaltos.get("") or [])
    return list(asaltos or [])


def filas_de(atleta: str, filas: Iterable[Any]) -> list[Any]:
    filas = [r for r in filas if getattr(r, "category", "") != CATEGORIA_FASE]
    if not atleta:
        return filas
    return [r for r in filas if getattr(r, "athlete", "") == atleta
            or getattr(r, "category", "") == "REFEREE STOP"]


def _por_atleta_y_asalto(intervalos: Iterable[Any]) -> list[tuple[str, int, list[Any]]]:
    grupos: dict[tuple[str, int], list[Any]] = {}
    for a in intervalos:
        grupos.setdefault((str(getattr(a, "athlete", "") or ""), int(getattr(a, "round", 0) or 0)), []).append(a)
    return [(atleta, ronda, tramos) for (atleta, ronda), tramos in grupos.items()]


def pausas(asaltos: Any, atleta: str, fps: float) -> dict[int, float]:
    from karlos_core.models.asaltos import Asaltos
    lista = asaltos_de(asaltos, atleta)
    if not lista:
        return {}
    rondas = Asaltos.de_lista(lista, total=max(1, len(lista)))
    salida = {}
    for n in range(1, rondas.total):
        fin, siguiente = rondas.fin(n), rondas.inicio(n + 1)
        if fin is not None and siguiente is not None and int(siguiente) - int(fin) > 1:
            salida[n] = (int(siguiente) - int(fin) - 1) / max(float(fps), 1.0)
    return salida


def nombre_de(atleta: str) -> str:
    from karlos_core import catalogo
    return catalogo.etiqueta(atleta) if atleta else "Bout (both)"


def filas_csv(fases: Any, asaltos: Any, fps: float) -> list[Any]:
    from karlos_core.models.annotation import Annotation
    from karlos_core.models.asaltos import Asaltos

    salida = []
    for atleta, marcas in marcas_por_atleta(fases).items():
        marcadas = Fases.de_lista(marcas)
        lista = asaltos_de(asaltos, atleta)
        if marcadas.vacias or not lista:
            continue
        rondas = Asaltos.de_lista(lista, total=max(1, len(lista)))
        for n in range(1, rondas.total + 1):
            if not rondas.completo(n):
                continue
            for t in marcadas.intervalos(rondas.inicio(n), rondas.fin(n)):
                salida.append(Annotation(
                    athlete=atleta, category=CATEGORIA_FASE, subcategory=CATEGORIA_FASE,
                    technique=t.estado, f_start=t.inicio, f_end=t.fin,
                    duration_s=t.segundos(fps), round=n))
    return salida


def quitar_fases_repetidas(filas: Iterable[Any]) -> list[Any]:
    vistos, salida = set(), []
    for r in filas:
        if getattr(r, "category", "") == CATEGORIA_FASE:
            clave = (str(getattr(r, "athlete", "") or ""), int(getattr(r, "f_start", 0)))
            if clave in vistos:
                continue
            vistos.add(clave)
        salida.append(r)
    return salida


def separar_fases(acciones: Iterable[Any]) -> tuple[list[Any], list[dict[str, Any]]]:
    marcas, resto = [], []
    for a in acciones:
        if (getattr(a, "category", "") == CATEGORIA_FASE
                and getattr(a, "technique", "") in ESTADOS):
            marcas.append({"fotograma": int(a.f_start), "fase": a.technique,
                           "atleta": str(getattr(a, "athlete", "") or "")})
        else:
            resto.append(a)
    return resto, marcas


