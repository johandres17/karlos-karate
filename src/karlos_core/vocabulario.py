from __future__ import annotations

from typing import Any

from karlos_core.formato import PREFIJO_PREGUNTA
from karlos_core.utils.merge_utils import parse_combined_level

PARADA = "REFEREE STOP"
FALTA = "PENALTY"
FALTA_POR_DEFECTO = "Conduct"
SIN_PUNTUACION = ("NONE", "No score")
DEL_NIVEL = (("stance", "stance"), ("target", "target"), ("action", "action_type"),
             ("contact", "contact"), ("sanction", "sanction"), ("reason", "reason"))
DATOS_DEL_DEPORTE = ("base_technique", "stance", "target", "action_type", "contact", "sanction", "reason", "follow_up")
LISTAS_DEL_COMBATE = (("category_types", "category_type"), ("competition_types", "competition_type"),
                      ("age_categories", "age_category"), ("disciplines", "discipline"),
                      ("phases", "event_phase"), ("corners", "corner"), ("guards", "guard"),
                      ("rounds", "num_rounds"), ("round_duration", "round_duration"),
                      ("weights", "weight_category"))


def parada(tipo: str) -> str:
    return f"Referee Stop - {tipo}"


def _hojas(valor: Any):
    if isinstance(valor, dict):
        for v in valor.values():
            yield from _hojas(v)
    elif isinstance(valor, (list, tuple)):
        for v in valor:
            yield from _hojas(v)
    elif isinstance(valor, str):
        yield valor


def de_nivel(tecnica: str, nivel: str, combinatorio: dict) -> list[tuple]:
    from karlos_core.models.technique import resolve_combat_action
    p = parse_combined_level(nivel)
    salida = [(campo, p[clave]) for clave, campo in DEL_NIVEL if p.get(clave)]
    salida += [("level", p[clave]) for clave in ("level", "limb", "target") if p.get(clave)]
    if nivel and (not p or "raw" in p):
        salida.append(("level", nivel))
    salida += [(PREFIJO_PREGUNTA + k, v) for k, v in (p.get("extra") or {}).items() if v]
    resuelta = resolve_combat_action(tecnica, p.get("stance", ""), combinatorio or {}) if p.get("stance") else tecnica
    salida.append(("technique", resuelta))
    if resuelta != tecnica:
        salida.append(("base_technique", tecnica))
    return salida


def faltas(paquete: Any, tipo: str) -> list[tuple]:
    return [("category", FALTA), ("subcategory", tipo)] + [
        ("technique", g) for g in paquete.reglamento.escalera_de_faltas]


def de_arbol(paquete: Any, arbol: Any) -> list[tuple]:
    if arbol is None:
        return []
    combinatorio = paquete.configuracion().get("combinatorial_map") or {}
    salida, pila = [], [arbol]
    while pila:
        a = pila.pop()
        paso = a.paso_actual()
        for _etiqueta, clave in (paso.opciones if paso is not None else ()):
            b = a.copiar()
            b.elegir(clave)
            if b.descartada:
                continue
            if not b.completa:
                pila.append(b)
                continue
            if b.es_falta:
                salida += faltas(paquete, b.falta_tipo or FALTA_POR_DEFECTO)
                continue
            tecnica, nivel, categoria, grupo = b.resultado()
            tipo = getattr(b, "tipo_de_parada", "")
            if categoria == PARADA and tipo:
                salida += [("category", PARADA), ("subcategory", PARADA), ("technique", parada(tipo))]
                sancion = parse_combined_level(nivel).get("sanction")
                if sancion:
                    salida.append(("sanction", sancion))
                continue
            salida += [("category", categoria), ("subcategory", grupo)] + de_nivel(tecnica, nivel, combinatorio)
            codigo = getattr(b, "codigo_de_puntuacion", None)
            if codigo:
                salida.append(("score", codigo))
    return salida


def de_configuracion(paquete: Any) -> list[tuple]:
    from karlos_core.models.no_identificable import motivos_no_identificable
    from karlos_core.tiempo_movimiento import CATEGORIA_FASE, estados_activos, rotulo_de_fase
    cfg = paquete.configuracion()
    combinatorio = cfg.get("combinatorial_map") or {}
    salida = [("score", p.codigo, p.nombre) for p in paquete.reglamento.puntuaciones]
    salida.append(("score",) + SIN_PUNTUACION)
    salida += [("level", n.get("name") if isinstance(n, dict) else n) for n in cfg.get("levels", [])]
    for grupo in cfg.get("taxonomy", []):
        salida += [("category", grupo.get("category")), ("subcategory", grupo.get("name"))]
        for t in grupo.get("techniques", []):
            salida.append(("technique", t["name"]))
            for dimension, valores in (t.get("levels_config") or {}).items():
                for v in valores:
                    salida += de_nivel(t["name"], f"{dimension}: {v}", combinatorio)
    salida += [("category", PARADA), ("subcategory", PARADA)]
    salida += [("technique", parada(p["name"])) for p in cfg.get("referee_stop_types", [])]
    if cfg.get("panel_de_faltas"):
        for _etiqueta, _tecla, tipo in getattr(paquete, "faltas_del_panel", lambda: ())():
            salida += faltas(paquete, tipo)
    salida += [("category", CATEGORIA_FASE), ("subcategory", CATEGORIA_FASE)]
    for e in estados_activos():
        salida += [("technique", e), ("state_key", e, rotulo_de_fase(e))]
    for _etiqueta, codigo in motivos_no_identificable():
        salida += [("reason", codigo), ("level", f"Reason: {codigo}")]
    datos = cfg.get("bout_info") or {}
    for clave, campo in LISTAS_DEL_COMBATE:
        if clave == "weights" and isinstance(datos.get(clave), dict) and not datos.get("category_types"):
            salida += [("gender", g) for g in datos[clave]]
        salida += [(campo, v) for v in _hojas(datos.get(clave))]
    salida += [("bout_ending", d[0], d[1]) for d in datos.get("decisions", []) if len(d) == 2]
    return salida


def campos_grabables(entradas) -> list[str]:
    salida = []
    for clave, *_x in entradas:
        if (clave in DATOS_DEL_DEPORTE or clave.startswith(PREFIJO_PREGUNTA)) and clave not in salida:
            salida.append(clave)
    return salida
