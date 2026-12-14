from __future__ import annotations

from collections import Counter
from typing import Any, Callable, Iterable, Optional

from karlos_core import catalogo
from karlos_core.formato import COMPETIDORES
from karlos_core.tiempo_movimiento import CATEGORIA_FASE

PARADA = "REFEREE STOP"

_NEUTRO: dict[str, Any] = {
    "tactica": ("Tactical action", ()),
    "pierna": ("Limb", ()),
    "lado": ("Side", ()),
    "zona": ("Target", ()),
    "resultados": (("Score", "Scored"), ("NoScore", "No point"), ("Foul", "Penalised")),
    "puntuadas": "Scored actions",
    "puntos": "Points",
    "puntos_de_sancion": "",
    "sanciones": "Penalties conceded",
    "sanciones_en_paradas": False,
}


def vocabulario() -> dict[str, Any]:
    propio = getattr(catalogo.activo(), "informe_tecnico", None)
    return {**_NEUTRO, **(propio() if propio else {})}


_CAMPOS = (("action_type", "Action"), ("stance", "Stance"), ("target", "Target"),
           ("contact", "Contact"), ("sanction", "Sanction"), ("reason", "Reason"),
           ("limb", "Limb"))


def dimensiones(fila: Any) -> dict[str, str]:
    from karlos_core.formato import PREFIJO_PREGUNTA
    salida: dict[str, str] = {}
    for parte in str(getattr(fila, "level", "") or "").split("|"):
        if ":" in parte:
            clave, valor = parte.split(":", 1)
            salida[clave.strip()] = valor.strip()
    datos = getattr(fila, "sport_specific_data", None) or {}
    for campo, nombre in _CAMPOS:
        if datos.get(campo):
            salida[nombre] = str(datos[campo])
    for clave, valor in datos.items():
        if isinstance(clave, str) and clave.startswith(PREFIJO_PREGUNTA) and valor:
            salida[clave[len(PREFIJO_PREGUNTA):]] = str(valor)
    return salida


def es_accion(fila: Any) -> bool:
    return getattr(fila, "category", "") not in (CATEGORIA_FASE, PARADA)


def resumen(filas: Iterable[Any], con_duracion: bool,
            puntos: Optional[Callable[[str], int]] = None) -> dict[str, Any]:
    filas = list(filas)
    puntos = puntos or (lambda _s: 0)
    es_sancion = catalogo.activo().es_sancion
    voc = vocabulario()
    atletas: dict[str, dict[str, Any]] = {}
    for codigo in COMPETIDORES:
        todas = [f for f in filas if getattr(f, "athlete", "") == codigo
                 and getattr(f, "category", "") != CATEGORIA_FASE]
        suyas = [f for f in todas if es_accion(f)]
        paradas = [f for f in todas if getattr(f, "category", "") == PARADA]
        con_puntos = ([f for f in paradas if puntos(getattr(f, "score", "") or "") > 0]
                      if voc["puntos_de_sancion"] else [])
        solo_paradas = [f for f in paradas if not any(f is g for g in con_puntos)]
        dims = [dimensiones(f) for f in suyas]
        r: dict[str, Any] = {
            "acciones": len(suyas),
            "por_tactica": Counter(d.get("Action", "") for d in dims if d.get("Action")),
            "por_categoria": Counter(getattr(f, "category", "") for f in suyas),
            "por_tecnica": Counter(getattr(f, "technique", "") for f in suyas),
            "por_pierna": Counter(d.get("Stance", "") for d in dims if d.get("Stance")),
            "por_lado": Counter(d.get("Sidedness", "") for d in dims if d.get("Sidedness")),
            "por_zona": Counter(d.get("Target", "") for d in dims if d.get("Target")),
            "por_resultado": Counter(d.get("Contact", "") for d in dims if d.get("Contact")),
            "por_acto": Counter(d.get("Sanction", "") for d in dims if d.get("Sanction")),
            "por_asalto": Counter(int(getattr(f, "round", 0) or 0) for f in suyas),
            "puntuadas": sum(1 for f in suyas if puntos(getattr(f, "score", "") or "") > 0),
            "puntos": sum(puntos(getattr(f, "score", "") or "") for f in suyas),
            "puntos_de_sancion": sum(puntos(getattr(f, "score", "") or "") for f in con_puntos),
            "sanciones": sum(1 for f in (todas if voc["sanciones_en_paradas"] else suyas)
                             if es_sancion(f)),
            "paradas": Counter(getattr(f, "technique", "") for f in solo_paradas),
        }
        if voc.get("preguntas"):
            r["por_pregunta"] = {pregunta[0]: Counter(d.get(pregunta[0], "") for d in dims
                                                      if d.get(pregunta[0]))
                                 for pregunta in voc["preguntas"]}
        if con_duracion:
            dur = [float(getattr(f, "duration_s", 0.0) or 0.0) for f in suyas]
            r["duracion_media_s"] = (sum(dur) / len(dur)) if dur else 0.0
            r["duracion_total_s"] = sum(dur)
        atletas[codigo] = r
    return {"atletas": atletas, "con_duracion": bool(con_duracion)}


def _orden(cuenta_por_atleta: list[Counter], primero: list[str] = ()) -> list[str]:
    total: Counter = Counter()
    for c in cuenta_por_atleta:
        total.update(c)
    fijas = [k for k in primero if k in total]
    resto = sorted((k for k in total if k not in primero), key=lambda k: (-total[k], k))
    return fijas + resto


def _tablas(r: dict[str, Any]) -> list[tuple[str, list[tuple[str, list[Any]]]]]:
    a = [r["atletas"][c] for c in COMPETIDORES]
    voc = vocabulario()
    tablas: list[tuple[str, list[tuple[str, list[Any]]]]] = []
    general = [("Actions", [x["acciones"] for x in a])]
    for clave in ("puntuadas", "puntos", "puntos_de_sancion", "sanciones"):
        if voc[clave]:
            general.append((voc[clave], [x[clave] for x in a]))
    if r["con_duracion"]:
        general += [("Mean action duration (s)", [round(x["duracion_media_s"], 2) for x in a]),
                    ("Total action time (s)", [round(x["duracion_total_s"], 1) for x in a])]
    tablas.append(("Overview", general))

    def tabla(titulo: str, clave: str, primero: list[str] = (), etiqueta=lambda k: k) -> None:
        cuentas = [x[clave] for x in a]
        filas = [(etiqueta(k), [c.get(k, 0) for c in cuentas]) for k in _orden(cuentas, primero)]
        if filas:
            tablas.append((titulo, filas))

    resultados = dict(voc["resultados"])
    tabla(voc["tactica"][0], "por_tactica", list(voc["tactica"][1]))
    tabla("Category", "por_categoria")
    tabla("Technique", "por_tecnica")
    for ident, titulo, orden in voc.get("preguntas", ()):
        cuentas = [x.get("por_pregunta", {}).get(ident, Counter()) for x in a]
        filas = [(k, [c.get(k, 0) for c in cuentas]) for k in _orden(cuentas, list(orden))]
        if filas:
            tablas.append((titulo, filas))
    tabla(voc["pierna"][0], "por_pierna", list(voc["pierna"][1]))
    tabla(voc["lado"][0], "por_lado", list(voc["lado"][1]))
    tabla(voc["zona"][0], "por_zona", list(voc["zona"][1]))
    tabla("Outcome", "por_resultado", list(resultados), lambda k: resultados.get(k, k))
    tabla("Prohibited act", "por_acto")
    rondas = _orden([x["por_asalto"] for x in a])
    if rondas:
        tablas.append(("Actions per round", [(f"Round {k}" if k else "No round",
                                              [x["por_asalto"].get(k, 0) for x in a])
                                             for k in sorted(rondas)]))
    tabla("Referee stops", "paradas", etiqueta=lambda k: k or "Stop")
    return tablas


