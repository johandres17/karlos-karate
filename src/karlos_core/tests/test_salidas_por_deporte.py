from __future__ import annotations

import re

import pytest

from karlos_core import catalogo
from karlos_core.config import SPORTS

OTROS = ("taekwondo", "box", "kickboxing")


@pytest.fixture(autouse=True)
def con_el_deporte(request):
    catalogo.establecer(request.node.callspec.params["deporte"])
    yield

KARATE = re.compile(
    r"\b(aka|yuko|waza(?:-ari)?|ippon|senshu|chui|hansoku|shikkaku|kiken|hantei|jogai|"
    r"mubobi|tsuki|zuki|geri|mawashi|kizami|gyaku|uraken|jodan|chudan|gedan|"
    r"atoshi\s*-?baraku|wkf|kumite|karate|yame|yme|hajime|shobu|tatami|dojo)\b", re.I)
_AO = re.compile(r"\bAO\b")


def _del_karate(textos) -> list[str]:
    return sorted({m.group(0) for t in textos for m in [*KARATE.finditer(t), *_AO.finditer(t)]})


def _combate(deporte):
    from karlos_core.models.annotation import Annotation
    catalogo.establecer(deporte)
    cfg = SPORTS[deporte]
    ataque = next(c for c in cfg["taxonomy"] if c["category"] == "ATTACK")
    tecnica = ataque["techniques"][0]["name"]
    puntua = next(c for c, v in cfg["scoring"].items() if v["points"] > 0)
    no_puntua = next(c for c, v in cfg["scoring"].items() if v["points"] == 0)
    parada = cfg["referee_stop_types"][0]["name"]
    return [
        Annotation(athlete="AKA", category="ATTACK", subcategory=ataque["name"], technique=tecnica,
                   level=cfg["levels"][0], score=puntua, f_start=300, f_end=320, round=1),
        Annotation(athlete="AO", category="ATTACK", subcategory=ataque["name"], technique=tecnica,
                   level=cfg["levels"][0], score=no_puntua, f_start=900, f_end=915, round=1),
        Annotation(athlete="AKA", category="REFEREE STOP", subcategory="REFEREE STOP",
                   technique=f"Referee Stop - {parada}", f_start=1200, f_end=1500, round=1),
    ]


@pytest.mark.parametrize("deporte", OTROS)
def test_el_libro_habla_del_deporte(deporte, tmp_path):
    from openpyxl import load_workbook
    em = catalogo.paquete(deporte).salidas().exportador()
    em.set_bout_info({"athlete_a_name": "Uno", "athlete_b_name": "Dos"})
    em.set_records(_combate(deporte))
    em.set_sport_id(deporte)
    em.set_fps(30.0)
    em.set_fight_info(0, 3600, 120.0)
    textos = []
    try:
        em.export_xlsx(str(tmp_path / "e.xlsx"))
    except ValueError:
        em.export_xlsx(str(tmp_path / "e.xlsx"), force=True)
    for hoja in load_workbook(tmp_path / "e.xlsx").worksheets:
        textos.append(hoja.title)
        textos += [str(v) for fila in hoja.iter_rows(values_only=True) for v in fila
                   if isinstance(v, str)]
    assert not _del_karate(textos)
    a = catalogo.paquete(deporte).competidores[0].etiqueta
    assert a in textos
    textos += [str(v) for _k, v in load_workbook(tmp_path / "e.xlsx").properties]
    assert not _del_karate(textos)


