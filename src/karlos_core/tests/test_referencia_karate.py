from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path

import pytest

from karlos_core import catalogo
from karlos_core.tests.apoyo_libro import celdas

RAIZ = Path(__file__).resolve().parents[3]
REFERENCIA = Path(__file__).parent / "datos" / "referencia_1_0"
_SCRIPTS = RAIZ / "scripts" / "referencia"
FPS = 30000 / 1001

COLUMNAS = {
    "n": "event_id", "t_s": "start_s", "active_s": "active_time_s", "phase": "period",
    "f_start": "start_frame", "f_end": "end_frame", "athlete": "athlete", "category": "category",
    "group": "group", "action": "action", "level": "level", "stance": "stance", "context": "context",
    "outcome": "outcome", "sanction": "sanction", "reason": "reason", "score": "score",
    "pts_aka": "points_a", "pts_ao": "points_b", "lead": "lead", "pen_aka": "sanctions_a",
    "pen_ao": "sanctions_b", "notes": "notes",
}

BOUT_INFO = {
    "Bout ID": "bout_id", "Competition Name": "competition_name", "Event Phase": "event_phase",
    "Category Type": "category_type", "Weight Category": "weight_category", "Pool / Group": "pool",
    "Tatami": "area", "Athlete A Name": "athlete_a_name", "Athlete A Country": "athlete_a_country",
    "Athlete A Club / Dojo": "athlete_a_club", "Athlete B Name": "athlete_b_name",
    "Athlete B Country": "athlete_b_country", "Athlete B Club / Dojo": "athlete_b_club",
    "Bout Number": "bout_number", "Round": "bout_round", "Evaluator Name": "evaluator_name",
    "Evaluator Institution": "evaluator_institution", "Analysis Date": "analysis_date",
    "Fight Start Frame": "fight_start_frame", "Fight End Frame": "fight_end_frame",
    "Fight Duration (s)": "fight_duration_s", "Total Active Time (s)": "active_time_s",
    "Total Stopped Time (s)": "stopped_time_s", "AKA Active Time (s)": "athlete_a_active_time_s",
    "AKA Stopped Time (s)": "athlete_a_stopped_time_s", "AO Active Time (s)": "athlete_b_active_time_s",
    "AO Stopped Time (s)": "athlete_b_stopped_time_s",
}
SIN_DATO_BOUT_INFO = {"Field", "Export Build", "Fight Overview", "Time Summary"}

COMPARACION = {
    "Fight Duration (s)": ("fight_duration_s", "fight_duration_s"),
    "Active Time (s)": ("athlete_a_active_time_s", "athlete_b_active_time_s"),
    "Stopped Time (s)": ("athlete_a_stopped_time_s", "athlete_b_stopped_time_s"),
    "Total Stopped Time (s)": ("athlete_a_stopped_time_s", "athlete_b_stopped_time_s"),
}
RETIRADAS_CON_LA_HOJA = {"Metric", "Total Techniques", "Techniques / min", "IPPON", "WAZA", "YUKO",
                         "Referee Stops", "Total Fouls", "Fouls (highest penalty reached)", "Most Used Technique"}


def _igual(viejo, nuevo) -> bool:
    if viejo in ("", None):
        return nuevo in ("", None)
    if nuevo in ("", None):
        return False
    if isinstance(nuevo, (int, float)) and not isinstance(nuevo, bool):
        try:
            return float(viejo) == float(nuevo)
        except ValueError:
            return False
    return str(viejo) == str(nuevo)


def _csv(ruta: Path):
    cabecera, lineas = {}, []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if linea.startswith("#"):
            limpia = linea[1:].strip()
            if ": " in limpia:
                k, v = limpia.split(": ", 1)
                cabecera[k] = v
        else:
            lineas.append(linea)
    return cabecera, list(csv.DictReader(lineas))


@pytest.fixture(scope="module")
def combates():
    if not (_SCRIPTS / "sintetico.py").exists():
        pytest.skip("los combates sintéticos de referencia no están en esta copia")
    sys.path.insert(0, str(_SCRIPTS))
    try:
        import sintetico
        return sintetico.combates()
    finally:
        sys.path.remove(str(_SCRIPTS))


def _libro(nombre, datos, destino: Path):
    anotaciones, bout, fs, fe = datos
    catalogo.establecer("karate")
    libro = catalogo.activo().salidas().libro_del_combate()
    duracion = ((fe - fs) / FPS) if fs is not None and fe is not None else None
    ruta = destino / f"{nombre}.xlsx"
    libro.escribir(ruta, anotaciones, bout_info=bout, video=f"{nombre}.mp4", fps=FPS, fight_start=fs,
                   fight_end=fe, fight_duration=duracion, evaluador="referencia", ocasion=1)
    return celdas(ruta)


def _diferencias_csv(cabecera, filas, nuevo):
    b = nuevo["bouts"][0]
    distintos = []
    esperado = {
        "video": b["video_file"], "competition": b["competition_name"], "phase": b["event_phase"],
        "category": b["category_type"], "weight": b["weight_category"], "bout_number": b["bout_number"],
        "bout_round": b["bout_round"], "evaluator": b["evaluator_name"],
        "institution": b["evaluator_institution"], "actions": b["n_events"],
        "session": f"{b['evaluator_id']}/{b['occasion']}", "fps": f"{b['fps']:.6f}",
        "aka": f"{b['athlete_a_name']} ({b['athlete_a_country']})",
        "ao": f"{b['athlete_b_name']} ({b['athlete_b_country']})",
        "fight": f"{b['fight_start_frame']}-{b['fight_end_frame']}",
        "round": ",".join(sorted({str(e["round"]) for e in nuevo["events"] if e["round"] is not None})),
    }
    for clave, valor in cabecera.items():
        if clave in ("karlos csv v2", "no grouping"):
            continue
        if clave not in esperado or not _igual(valor, esperado[clave]):
            distintos.append(f"# {clave}: {valor!r} -> {esperado.get(clave)!r}")
    eventos = {e["event_id"]: e for e in nuevo["events"]}
    if len(eventos) != len(filas):
        distintos.append(f"{len(filas)} filas en el CSV y {len(eventos)} en events")
    for fila in filas:
        e = eventos.get(int(fila["n"]), {})
        for viejo, columna in COLUMNAS.items():
            if not _igual(fila[viejo], e.get(columna, "AUSENTE")):
                distintos.append(f"n={fila['n']} {viejo}: {fila[viejo]!r} -> {columna}={e.get(columna)!r}")
    return distintos


def _diferencias_xlsx(hojas, nuevo):
    b = nuevo["bouts"][0]
    distintos, retiradas = [], set()
    for campo, valor in hojas["Bout Info"]:
        if campo is None or campo in SIN_DATO_BOUT_INFO:
            continue
        if campo not in BOUT_INFO or not _igual(valor, b.get(BOUT_INFO[campo], "AUSENTE")):
            distintos.append(f"Bout Info {campo}: {valor!r} -> {b.get(BOUT_INFO.get(campo))!r}")
    for metrica, aka, ao in hojas["Athlete Comparison"]:
        if metrica in COMPARACION:
            col_a, col_b = COMPARACION[metrica]
            if metrica == "Fight Duration (s)" and b[col_a] is None and (aka, ao) == ("0", "0"):
                continue
            if not (_igual(aka, b[col_a]) and _igual(ao, b[col_b])):
                distintos.append(f"Athlete Comparison {metrica}: {aka!r}/{ao!r} -> {b[col_a]!r}/{b[col_b]!r}")
        else:
            retiradas.add(metrica)
    return distintos, retiradas


def test_los_combates_sinteticos_tienen_cada_valor_de_la_1_0_en_su_celda(combates, tmp_path):
    vistos = 0
    for nombre, datos in combates.items():
        cabecera, filas = _csv(REFERENCIA / nombre / "combate.csv")
        xlsx = json.loads((REFERENCIA / nombre / "exportacion_xlsx.json").read_text(encoding="utf-8"))
        if not datos[0]:
            assert xlsx["nota"].startswith("ERROR ValueError") and not filas
            with pytest.raises(ValueError):
                _libro(nombre, datos, tmp_path)
            continue
        nuevo = _libro(nombre, datos, tmp_path)
        assert _diferencias_csv(cabecera, filas, nuevo) == []
        distintos, retiradas = _diferencias_xlsx(xlsx["hojas"], nuevo)
        assert distintos == []
        assert retiradas == RETIRADAS_CON_LA_HOJA
        vistos += 1
    assert vistos == 2


def test_los_combates_reales_tienen_cada_valor_de_la_1_0_en_su_celda(tmp_path):
    local = os.environ.get("KARLOS_REFERENCIAS")
    if not local:
        pytest.skip("sin KARLOS_REFERENCIAS: los combates reales solo están en local")
    local = Path(local)
    from karlos_core.controllers.session_manager import SessionManager
    ref = local / "1.0"
    for sesion in sorted((local / "entradas").glob("*.karlos")):
        nombre = sesion.name.split("_")[0]
        datos = json.loads(sesion.read_text(encoding="utf-8"))
        anotaciones = [SessionManager.annotation_from_dict(a) for a in datos.get("annotations", [])]
        nuevo = _libro(nombre, (anotaciones, datos.get("bout_info") or {}, datos.get("fight_start"),
                                datos.get("fight_end")), tmp_path)
        cabecera, filas = _csv(ref / nombre / "combate.csv")
        assert _diferencias_csv(cabecera, filas, nuevo) == []
