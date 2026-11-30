from __future__ import annotations

import csv
import io
import re
from pathlib import Path

from karlos_core.models.annotation import Annotation
from karlos_core.models.fases import STOPPAGE

VERSION = 2
COLUMNAS = ["n", "t_s", "active_s", "phase", "f_start", "f_end", "athlete",
            "category", "group", "action", "level", "stance",
            "context", "outcome", "sanction", "reason", "score",
            "pts_aka", "pts_ao",
            "lead", "pen_aka", "pen_ao", "notes"]


def _lado(etiqueta: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", etiqueta.lower()).strip("_") or "x"


def _columnas(deporte) -> list[str]:
    a, b = (_lado(c.etiqueta) for c in deporte.competidores)
    nombres = {"pts_aka": f"pts_{a}", "pts_ao": f"pts_{b}",
               "pen_aka": f"pen_{a}", "pen_ao": f"pen_{b}"}
    return [nombres.get(c, c) for c in COLUMNAS]


def _area(deporte) -> str:
    return str(deporte.configuracion().get("bout_info", {}).get("area", "tatami"))


COMBATE_S = 180.0

_EXTRA = [("stance", "stance"),
          ("action_type", "context"), ("contact", "outcome"),
          ("sanction", "sanction"),
          ("reason", "reason")]

_CABECERA = [("competition", "competition_name"), ("phase", "event_phase"),
             ("category", "category_type"), ("weight", "weight_category"),
             ("pool", "pool"), ("tatami", "tatami"),
             ("bout_number", "bout_number"), ("bout_round", "bout_round"),
             ("evaluator", "evaluator_name"),
             ("institution", "evaluator_institution"),
             ("ending", "bout_ending"), ("winner", "bout_winner")]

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
    puntos = {"AKA": 0, "AO": 0}
    salida = {}
    for a in anotaciones:
        salida[id(a)] = (puntos["AKA"], puntos["AO"])
        valor = valor_de(a.score)
        if valor and a.athlete in puntos:
            puntos[a.athlete] += valor
    return salida


_PELDAÑOS = ("chui", "hansoku", "shikkaku")


def es_sancion(a) -> bool:
    texto = f"{a.category} {a.technique}".lower()
    ligada = bool((a.sport_specific_data or {}).get("sanction"))
    return bool(ligada or a.category == "PENALTY"
                or any(p in texto for p in _PELDAÑOS))


def _sanciones(anotaciones, es=None) -> dict:
    es = es or es_sancion
    cuenta = {"AKA": 0, "AO": 0}
    salida = {}
    for a in anotaciones:
        salida[id(a)] = (cuenta["AKA"], cuenta["AO"])
        if es(a) and a.athlete in cuenta:
            cuenta[a.athlete] += 1
    return salida


def _fase(activo: float) -> str:
    if activo <= COMBATE_S:
        return f"Minute_{int(activo // 60) + 1}"
    return "Atoshibaraku"


def _nivel(a) -> str:
    nivel = a.level or ""
    if " | " not in nivel:
        return nivel
    from karlos_core.utils.merge_utils import parse_combined_level
    partes = parse_combined_level(nivel)
    return partes.get("level") or partes.get("limb") or ""


def componer(anotaciones, *, bout_info=None, video="", fps=30.0,
             fight_start=None, fight_end=None, evaluador="", ocasion=1) -> str:
    from karlos_core import catalogo
    deporte = catalogo.activo()
    bout = dict(bout_info or {})
    def _clave(a):
        return (a.f_start, a.f_end)
    orden = sorted(anotaciones, key=_clave)

    cab = [f"karlos csv v{VERSION}"]
    from karlos_core.formato import ESQUEMA, analisis_de
    from karlos_core.identidad import programa
    analisis = analisis_de(bout)
    cab.append(f"analysis: {analisis}")
    cab.append(f"program: {programa()}")
    cab.append(f"schema: {ESQUEMA}")
    if video:
        cab.append(f"video: {Path(video).name}")
    cab.append(f"fps: {fps:.6f}")
    if fight_start is not None and fight_end is not None:
        cab.append(f"fight: {int(fight_start)}-{int(fight_end)}")
    for clave, origen in _CABECERA:
        valor = str(bout.get(origen, "") or "").strip()
        if valor:
            cab.append(f"{_area(deporte) if clave == 'tatami' else clave}: {valor}")
    a_lado, b_lado = (_lado(c.etiqueta) for c in deporte.competidores)
    nombre_de = {c.codigo: c.etiqueta for c in deporte.competidores}
    for lado, nombre, pais in ((a_lado, "athlete_a_name", "athlete_a_country"),
                               (b_lado, "athlete_b_name", "athlete_b_country")):
        n = str(bout.get(nombre, "") or "").strip()
        p = str(bout.get(pais, "") or "").strip()
        if n or p:
            cab.append(f"{lado}: {n}{f' ({p})' if p else ''}")
    for lado, clave in ((a_lado, "athlete_a_guard"), (b_lado, "athlete_b_guard")):
        guardia = str(bout.get(clave, "") or "").strip()
        if guardia:
            cab.append(f"{lado}_guard: {guardia}")
    rondas = {getattr(a, "round", 0) for a in orden} - {0, None}
    if len(rondas) == 1:
        cab.append(f"round: {rondas.pop()}")
    if evaluador:
        cab.append(f"session: {evaluador}/{ocasion}")
    cab.append(f"actions: {len(orden)}")
    cab.append("no grouping: each row is one action; sequences are assembled "
               "during data processing")

    activo = _juego_efectivo(orden, fps or 30.0, fight_start, analisis == "time_motion")
    sin_paradas = analisis == "technical_tactical"
    marcador = _marcador(orden)
    sancion = _sanciones(orden, deporte.es_sancion)

    preguntas = _preguntas_extra(orden)

    asaltos_marcados = deporte.reglamento.asaltos > 1 and any(
        int(getattr(a, "round", 0) or 0) > 0 for a in orden)

    def _fase_de(a) -> str:
        if deporte.reglamento.asaltos > 1 and a.round:
            return f"Round_{a.round}"
        if asaltos_marcados:
            return "Outside_rounds"
        if sin_paradas:
            return ""
        return deporte.reglamento.fase(activo[id(a)])

    escritas = orden
    if orden and all(getattr(a, "category", "") == "PHASE" for a in orden):
        lado = {c.codigo: i for i, c in enumerate(deporte.competidores)}
        escritas = sorted(orden, key=lambda a: (lado.get(a.athlete, len(lado)),
                                                int(getattr(a, "round", 0) or 0),
                                                a.f_start, a.f_end))

    buf = io.StringIO()
    for linea in cab:
        buf.write(f"# {linea}\n")
    escritor = csv.writer(buf, lineterminator="\n")
    escritor.writerow(_columnas(deporte) + [_columna_de(k) for k in preguntas])
    for i, a in enumerate(escritas, 1):
        extra = getattr(a, "sport_specific_data", None) or {}
        escritor.writerow([
            i,
            round(a.f_start / fps, 2) if fps else "",
            "" if sin_paradas else round(activo[id(a)], 2),
            _fase_de(a),
            int(a.f_start), int(a.f_end),
            nombre_de.get(a.athlete, a.athlete), a.category,
            "" if a.subcategory == a.category else a.subcategory,
            a.technique,
            _nivel(a),
            *[extra.get(k, "") or "" for k, _col in _EXTRA],
            a.score or "",
            marcador[id(a)][0], marcador[id(a)][1],
            (marcador[id(a)][0] - marcador[id(a)][1])
            * (1 if a.athlete == "AKA" else -1 if a.athlete == "AO" else 0),
            sancion[id(a)][0], sancion[id(a)][1],
            (a.notes or "").replace("\n", " "),
            *[extra.get(k, "") or "" for k in preguntas],
        ])
    return buf.getvalue()


_CONOCIDAS = frozenset(COLUMNAS) | {"seq", "combo", "vs"}


def _conocidas() -> frozenset:
    from karlos_core import catalogo
    return _CONOCIDAS | frozenset(_columnas(catalogo.activo()))


def _preguntas_extra(orden) -> list[str]:
    from karlos_core.formato import PREFIJO_PREGUNTA
    vistas: list[str] = []
    for a in orden:
        for k in (getattr(a, "sport_specific_data", None) or {}):
            if k.startswith(PREFIJO_PREGUNTA) and k not in vistas:
                vistas.append(k)
    return vistas


def _columna_de(clave: str) -> str:
    from karlos_core.formato import PREFIJO_PREGUNTA
    nombre = clave[len(PREFIJO_PREGUNTA):]
    return f"q_{nombre}" if nombre.lower() in {c.lower() for c in _conocidas()} else nombre


def _clave_de(columna: str) -> str:
    from karlos_core.formato import PREFIJO_PREGUNTA
    nombre = columna
    if columna.startswith("q_") and columna[2:].lower() in {c.lower() for c in _conocidas()}:
        nombre = columna[2:]
    return f"{PREFIJO_PREGUNTA}{nombre}"


def escribir(ruta, anotaciones, **kw) -> str:
    ruta = Path(ruta)
    ruta.write_text(componer(anotaciones, **kw), encoding="utf-8")
    return str(ruta)


def leer(ruta) -> tuple[dict, list[Annotation]]:
    texto = Path(ruta).read_text(encoding="utf-8-sig")
    cabecera: dict[str, str] = {}
    cuerpo: list[str] = []
    for linea in texto.splitlines():
        if linea.startswith("#"):
            limpia = linea.lstrip("#").strip()
            if ":" in limpia:
                k, v = limpia.split(":", 1)
                cabecera[k.strip()] = v.strip()
            elif limpia.lower().startswith("karlos csv"):
                cabecera["version"] = limpia.split("v")[-1]
            continue
        cuerpo.append(linea)

    nombre_video = cabecera.get("video", "")
    conocidas = _conocidas()
    from karlos_core import catalogo
    codigo_de = {c.etiqueta: c.codigo for c in catalogo.activo().competidores}
    anotaciones: list[Annotation] = []
    for fila in csv.DictReader(io.StringIO("\n".join(cuerpo))):
        try:
            ini, fin = int(fila["f_start"]), int(fila["f_end"])
        except (KeyError, TypeError, ValueError):
            continue
        extra = {k: fila[col] for k, col in _EXTRA if fila.get(col)}
        for col, valor in fila.items():
            if col and col not in conocidas and (valor or "").strip():
                extra[_clave_de(col)] = valor
        seq = (fila.get("seq") or "").strip()
        if seq:
            extra["sequence_id"] = f"SEQ_{int(seq):03d}" if seq.isdigit() else seq
        anotaciones.append(Annotation(
            athlete=codigo_de.get(fila.get("athlete", "") or "", fila.get("athlete", "") or ""),
            category=fila.get("category", "") or "",
            subcategory=(fila.get("group") or fila.get("category") or ""),
            technique=fila.get("action", "") or "",
            level=fila.get("level", "") or "",
            score=fila.get("score", "") or "",
            f_start=ini, f_end=fin,
            duration_s=(None if (cabecera.get("analysis") or "").strip() == "technical_tactical"
                        else max(0.0, (fin - ini) / float(cabecera.get("fps", 30) or 30))),
            active_play_s=float(fila["active_s"]) if (
                fila.get("active_s") or "").strip() else None,
            video_file=nombre_video,
            round=int(cabecera["round"]) if str(
                cabecera.get("round", "")).strip().isdigit() else 0,
            notes=fila.get("notes", "") or "",
            sport_specific_data=extra,
        ))
    return cabecera, anotaciones


def buscar_video(ruta_csv, cabecera: dict) -> str:
    nombre = cabecera.get("video", "").strip()
    if not nombre:
        return ""
    base = Path(ruta_csv).resolve().parent
    for carpeta in (base, base.parent, base.parent / "videos", base / "videos"):
        try:
            candidato = carpeta / nombre
        except (OSError, ValueError):
            continue
        if candidato.is_file():
            return str(candidato)
    for candidato in base.parent.rglob(nombre):
        if candidato.is_file():
            return str(candidato)
    return ""
