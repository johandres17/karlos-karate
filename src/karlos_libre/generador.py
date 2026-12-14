from __future__ import annotations

from typing import Any

from karlos_libre import protocolo as pr

_COLORES = {
    "background": "#0B0D10", "panel": "#14171C", "border": "#22262E", "text": "#E1E7EF",
    "muted": "#798394", "aka": "#E5534B", "ao": "#4384E6", "punch": "#208B7A",
    "kick": "#3866C2", "sweep": "#854C9E", "state": "#637083", "accent": "#E8B33A",
    "green": "#2B9E66", "yellow": "#D5A021",
}
_COLOR_DE_CATEGORIA = {"ATTACK": "#208B7A", "DEFENSE": "#637083", "TACTICS": "#F58732"}
_VIDEO = {
    "speed_options": [1.50, 1.25, 1.0, 0.5, 0.25, 0.125],
    "speed_labels": ["1.50x", "1.25x", "1x", "0.5x", "0.25x", "0.125x"],
    "default_speed_index": 2,
    "wheel_step_small": 1, "wheel_step_medium": 2, "wheel_step_large": 5,
    "wheel_threshold_small": 120, "wheel_threshold_medium": 240, "wheel_threshold_large": 480,
}


def _abreviatura(texto: str, usadas: set[str]) -> str:
    base = "".join(ch for ch in pr.slug(texto).upper() if ch.isalnum())[:3] or "X"
    candidato, n = base, 2
    while candidato in usadas:
        candidato = f"{base[:2]}{n}"
        n += 1
    usadas.add(candidato)
    return candidato


def taxonomia(p: dict) -> list[dict[str, Any]]:
    grupos: dict[str, list[dict]] = {}
    usadas: set[str] = set()
    for o in p["levels"][0]["options"]:
        dims = {p["levels"][i]["id"]: [x["label"] for x in p["levels"][i]["options"]]
                for i in pr.posibles_tras(p, o["id"])}
        categoria = pr.categoria_de(p, o["id"])
        grupos.setdefault(categoria, []).append({
            "name": o["label"], "abbr": _abreviatura(o["label"], usadas),
            "has_level": bool(dims), "shortcut": "", "levels_config": dims})
    salida = [{"name": cat, "category": cat, "color": _COLOR_DE_CATEGORIA[cat], "range": "",
               "scoring_rules": {}, "techniques": tecnicas}
              for cat, tecnicas in grupos.items()]
    salida.append({"name": "UNIDENTIFIED", "category": "UNIDENTIFIED", "color": "#8A8F98",
                   "range": "", "scoring_rules": {},
                   "techniques": [{"name": "Unidentifiable", "abbr": "N/I", "has_level": False,
                                   "shortcut": ""}]})
    salida.append({"name": "REFEREE", "category": "REFEREE STOP", "color": "#D5A021",
                   "range": "", "scoring_rules": {},
                   "techniques": [{"name": "Referee Stop", "abbr": "STP", "has_level": False,
                                   "shortcut": "Ctrl+R"}]})
    return salida


def puntuacion(p: dict) -> dict[str, dict[str, Any]]:
    donde = pr.nivel_de_puntos(p)
    if donde is None:
        return {}
    salida = {}
    for n, o in enumerate(p["levels"][donde]["options"], 1):
        valor = pr.puntos_de(p, o["id"])
        salida[o["label"]] = {"points": valor, "label": o["label"],
                              "color": "#2B9E66" if valor else "#798394",
                              "shortcut": str(n % 10)}
    return salida


def configuracion(entrada: dict) -> dict[str, Any]:
    p = pr.con_huella(entrada)
    asaltos = p["rounds"]["count"]
    duracion = p["rounds"]["duration_s"]
    a, b = p["competitors"]
    minutos = f"{duracion // 60} min" if duracion % 60 == 0 else f"{duracion} s"
    return {
        "time_motion": {
            "gap_s": 2.0,
            "phases": list(pr.ESTADOS),
            "letters": [],
            "default_analysis": "complete",
            "phases_per_athlete": True,
            "remove_key": "Shift+1",
            "phase_labels": dict(p["states"]),
            "method_note": (
                f"The states and their names are those of the user-defined protocol "
                f"{pr.describir(p)} (fingerprint {p['fingerprint'][:12]}). Marked: keyed in "
                f"with 1, 2, 3 and 4. Derived: from the annotated actions and the referee stops."),
            "analyses": [("Technical-tactical", "technical_tactical"),
                         ("Time-motion", "time_motion"),
                         ("Integrated", "complete")],
        },
        "app": {"min_width": 1440, "min_height": 860, "font_family": "", "font_size": 11},
        "sport": {"id": pr.ID_DEPORTE, "name": p["name"], "short": "ST",
                  "athlete_a_label": a, "athlete_b_label": b},
        "colors": dict(_COLORES),
        "levels": [],
        "scoring": puntuacion(p),
        "taxonomy": taxonomia(p),
        "referee_stop_types": [{"name": s, "abbr": s[:3].upper() or "STP", "shortcut": "",
                                "color": "#D5A021"} for s in p["stops"]],
        "rules": {
            "discipline": p["name"],
            "rounds": asaltos,
            "round_s": duracion,
            "rest_s": 60,
            "sanctions": ["SANCTION"],
            "sanction_marks": [],
        },
        "bout_info": {
            "area": "area",
            "decisions": [],
            "guards": [],
            "competition_types": [],
            "rounds": [str(asaltos)],
            "round_duration": {str(asaltos): [minutos]},
            "phases": ["Eliminations", "Round of 32", "Round of 16", "Quarter-Final",
                       "Semi-Final", "Final"],
        },
        "video": dict(_VIDEO),
    }


def textos(entrada: dict) -> dict[str, dict[str, str]]:
    p = pr.normalizar(entrada)
    descripcion = f"Studio · v{p['version']}"
    return {"bout.tatami": {"es": "Área", "en": "Area", "fr": "Aire", "pt": "Área", "it": "Area", "ja": "エリア"},
            "bout.club": {"es": "Club", "en": "Club", "fr": "Club", "pt": "Clube", "it": "Club", "ja": "クラブ"},
            "deporte.descripcion": {lengua: descripcion
                                    for lengua in ("es", "en", "fr", "pt", "it", "ja")}}
