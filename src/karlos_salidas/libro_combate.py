from __future__ import annotations

import copy
import json
import math
import re
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from karlos_core import catalogo
from karlos_core.deporte import huella_de, protocolo_de
from karlos_core.formato import COMPETIDORES, analisis_de
from karlos_core.identidad import programa
from karlos_core.models.annotation import Annotation
from karlos_salidas import calculos_libro as calculos
from karlos_salidas.esquema_libro import (BASE, CLAVES_BOUT_INFO, EXTRAS_COMUNES, FORMATO, HIJAS, HOJAS, TIPOS,
                                          VERSION, construir, termino)

LIMITE = 32767


def _texto(valor):
    if len(valor.encode("utf-16-le")) // 2 > LIMITE:
        raise ValueError(f"Cell text exceeds the Excel limit of {LIMITE} characters.")
    valor = re.sub(r"_x[0-9a-fA-F]{4}_", lambda m: "_x005F_" + m[0][1:], valor)
    return "".join(f"_x{ord(c):04X}_" if ord(c) < 32 and c not in "\n\t" or ord(c) in (65534, 65535) else c for c in valor)


def _sin_escape(valor):
    return re.sub(r"_x([0-9a-fA-F]{4})_", lambda m: chr(int(m[1], 16)), valor)


def convertir(valor, tipo):
    if valor is None or valor == "":
        return None
    if tipo in ("text", "datetime"):
        return str(valor)
    if isinstance(valor, bool):
        raise ValueError("Invalid numeric cell.")
    numero = float(valor)
    if not math.isfinite(numero) or tipo == "integer" and numero != int(numero):
        raise ValueError("Invalid numeric cell.")
    return int(numero) if tipo == "integer" else numero


def _celda(celda, valor, columna=None, formato=None):
    if valor is None or valor == "":
        return
    if columna is None or columna.tipo in ("text", "datetime"):
        celda._value = _texto(str(valor))
        celda.data_type = "s"
    else:
        numero = convertir(valor, columna.tipo)
        celda.value = int(numero) if numero == int(numero) and columna.tipo == "number" and formato == "0" else numero
    if columna is not None:
        celda.number_format = formato or columna.formato


def preparar(anotaciones, *, bout_info=None, video="", fps=30.0, fight_start=None,
             fight_end=None, evaluador="default", ocasion=1, session_key=None,
             asaltos=None, asaltos_por_atleta=None, fases=None, hueco_s=2.0,
             derivar=None, passed_validation=None, fight_duration=None,
             evaluator_id=None, occasion=None):
    evaluador = evaluator_id if evaluator_id is not None else evaluador
    ocasion = occasion if occasion is not None else ocasion
    info = copy.deepcopy(bout_info or {})
    modo = analisis_de(info)
    clave = session_key or f"{Path(video).stem or 'bout'}__{evaluador or 'default'}__{ocasion}" + (
        {"time_motion": "__tm", "technical_tactical": "__tt"}.get(modo, ""))
    return {"session_key": clave, "bout_info": info, "annotations": copy.deepcopy(list(anotaciones)),
            "video": Path(video).name, "fps": fps or 30.0, "fight_start": fight_start,
            "fight_end": fight_end, "evaluator_id": evaluador or "default", "occasion": ocasion,
            "asaltos": copy.deepcopy(asaltos or []), "asaltos_por_atleta": copy.deepcopy(asaltos_por_atleta or {}),
            "fases": copy.deepcopy(fases), "gap_s": hueco_s,
            "derive": modo != "technical_tactical" if derivar is None else derivar,
            "passed_validation": passed_validation, "fight_duration": fight_duration}


def _atleta(codigo, paquete):
    return {"athlete_side": "A" if codigo == COMPETIDORES[0] else "B" if codigo == COMPETIDORES[1] else None,
            "athlete": next((c.etiqueta for c in paquete.competidores if c.codigo == codigo), None)}


def _codigo(lado):
    return COMPETIDORES[0] if lado == "A" else COMPETIDORES[1] if lado == "B" else ""


def _eventos(sesion, paquete, mapa):
    fps, inicio = sesion["fps"], sesion["fight_start"]
    modo = analisis_de(sesion["bout_info"])
    orden = sorted(sesion["annotations"], key=lambda a: (a.f_start, a.f_end))
    activo = calculos._juego_efectivo(orden, fps, inicio, modo == "time_motion")
    marcador = calculos._marcador(orden)
    sanciones = calculos._sanciones(orden, paquete.es_sancion)
    marcados = paquete.reglamento.asaltos > 1 and any(int(a.round or 0) > 0 for a in orden)
    if orden and all(a.category == "PHASE" for a in orden):
        lados = {c.codigo: i for i, c in enumerate(paquete.competidores)}
        orden = sorted(orden, key=lambda a: (lados.get(a.athlete, len(lados)), int(a.round or 0), a.f_start, a.f_end))
    filas = []
    for n, a in enumerate(orden, 1):
        if paquete.reglamento.asaltos > 1 and a.round:
            periodo = f"Round_{a.round}"
        elif marcados:
            periodo = "Outside_rounds"
        elif modo == "technical_tactical":
            periodo = ""
        else:
            periodo = paquete.reglamento.fase(activo[id(a)])
        puntos_a, puntos_b = marcador[id(a)]
        fila = {"session_key": sesion["session_key"], "event_id": n, "round": a.round or None,
                "period": periodo, "start_frame": int(a.f_start), "end_frame": int(a.f_end),
                "start_s": round(a.f_start / fps, 2) if fps else None, "duration_s": a.duration_s,
                "active_time_s": None if modo == "technical_tactical" else round(activo[id(a)], 2),
                **_atleta(a.athlete, paquete), "category": a.category,
                "group": "" if a.subcategory == a.category else a.subcategory,
                "action": a.technique, "level": calculos._nivel(a), "score": a.score,
                "points": paquete.reglamento.puntos(a.score), "points_a": puntos_a, "points_b": puntos_b,
                "lead": (puntos_a - puntos_b) * (1 if a.athlete == COMPETIDORES[0] else -1 if a.athlete == COMPETIDORES[1] else 0),
                "sanctions_a": sanciones[id(a)][0], "sanctions_b": sanciones[id(a)][1],
                "notes": a.notes, "recorded_at": a.timestamp}
        for clave, valor in (a.sport_specific_data or {}).items():
            if clave in mapa and valor is not None and valor != "":
                fila[mapa[clave]] = valor if isinstance(valor, str) else str(valor)
        filas.append(fila)
    return filas


def avisos(sesion):
    filas = sesion["annotations"]
    if not filas:
        return ["No records to export."]
    problemas = []
    for i, a in enumerate(filas):
        if a.level and " | " in a.level:
            problemas.append(f"Row {i}: Level '{a.level}' contains unparsed ' | '. "
                             "This indicates a combined level string that was not "
                             "parsed by parse_combined_level().")
    duracion = sesion.get("fight_duration")
    if duracion and duracion > 0:
        from karlos_core.utils.merge_utils import merge_referee_stop_intervals
        fps = 30.0
        if sesion["fight_start"] is not None and sesion["fight_end"] is not None:
            fotogramas = sesion["fight_end"] - sesion["fight_start"]
            if fotogramas > 0:
                fps = fotogramas / duracion
        parado = merge_referee_stop_intervals(filas, fps)
        activo = max(0.0, duracion - parado)
        if abs(activo + parado - duracion) > 1.0:
            problemas.append(f"Time validation failed: Total Active ({activo:.2f}s) + Total Stopped ({parado:.2f}s) = {activo + parado:.2f}s, but fight_duration = {duracion:.2f}s (tolerance=1.0s).")
    return problemas


def _combate(s, paquete):
    info = s["bout_info"]
    fps, ini, fin = s["fps"], s["fight_start"], s["fight_end"]
    dur = s.get("fight_duration")
    if dur is None and ini is not None and fin is not None:
        dur = abs(fin - ini) / fps
    fila = {k: info.get(k) for k in CLAVES_BOUT_INFO}
    fila.update({"session_key": s["session_key"], "bout_id": info.get("bout_id"),
                 "sport": paquete.id, "analysis_mode": analisis_de(info), "evaluator_id": s["evaluator_id"],
                 "occasion": s["occasion"], "video_file": s["video"], "fps": fps,
                 "fight_start_frame": ini, "fight_end_frame": fin,
                 "fight_duration_s": round(dur, 2) if dur is not None else None,
                 "area": info.get("tatami", info.get("area")),
                 "n_events": len(s["annotations"]), "passed_validation": s["passed_validation"],
                 "tm_gap_s": s["gap_s"], "tm_derive": int(bool(s["derive"]))})
    for lado, c in zip(("a", "b"), paquete.competidores):
        fila[f"athlete_{lado}_label"] = c.etiqueta
        fila[f"points_{lado}_final"] = sum(paquete.reglamento.puntos(a.score) for a in s["annotations"] if a.athlete == c.codigo)
    if analisis_de(info) == "complete":
        from karlos_core.utils.merge_utils import merge_referee_stop_intervals
        usado = (fin - ini) / dur if ini is not None and fin is not None and dur and dur > 0 and fin - ini > 0 else 30.0
        parado = merge_referee_stop_intervals(s["annotations"], usado)
        fila["stopped_time_s"] = round(parado, 2)
        fila["active_time_s"] = round(max(0.0, (dur or 0.0) - parado), 2)
        for lado, c in zip(("a", "b"), paquete.competidores):
            parado_at = sum(a.duration_s or 0.0 for a in s["annotations"] if a.category == "REFEREE STOP" and a.athlete == c.codigo)
            fila[f"athlete_{lado}_stopped_time_s"] = round(parado_at, 2)
            fila[f"athlete_{lado}_active_time_s"] = round(max(0.0, (dur or 0.0) - parado_at), 2)
    return fila


def _rondas(s, paquete):
    salida = []
    grupos = list(s["asaltos"].items()) if isinstance(s["asaltos"], dict) else [("", s["asaltos"])]
    grupos += list(s["asaltos_por_atleta"].items())
    for atleta, rondas in grupos:
        for r in rondas or []:
            ini, fin = r.get("inicio"), r.get("fin")
            salida.append({"session_key": s["session_key"], **_atleta(atleta, paquete), "round": r["asalto"],
                           "start_frame": ini, "end_frame": fin,
                           "start_s": round(ini / s["fps"], 2) if ini is not None else None,
                           "end_s": round(fin / s["fps"], 2) if fin is not None else None,
                           "duration_s": round((fin - ini + 1) / s["fps"], 2) if ini is not None and fin is not None else None})
    return salida


def _marcas_de_fase(s, paquete):
    from karlos_core.tiempo_movimiento import rotulo_de_fase
    return [{"session_key": s["session_key"], **_atleta(m.get("atleta", ""), paquete), "mark_n": n,
             "start_frame": m.get("fotograma"), "state_key": m.get("fase"), "state": rotulo_de_fase(m.get("fase"))}
            for n, m in enumerate(s["fases"] or [], 1)]


def _tecnico(s, paquete):
    from karlos_core.informe_tecnico import _tablas, resumen, vocabulario
    r = resumen(s["annotations"], analisis_de(s["bout_info"]) != "technical_tactical", paquete.reglamento.puntos)
    voc = vocabulario()
    claves = {"Actions": "actions", "Mean action duration (s)": "mean_action_duration_s", "Total action time (s)": "total_action_time_s"}
    claves.update({voc[k]: v for k, v in (("puntuadas", "scored_actions"), ("puntos", "points"), ("puntos_de_sancion", "sanction_points"), ("sanciones", "sanctions")) if voc[k]})
    dimensiones = {"Category": "category", "Technique": "technique", "Outcome": "outcome", "Prohibited act": "prohibited_act", "Actions per round": "round", "Referee stops": "referee_stop"}
    dimensiones.update({voc[k][0]: v for k, v in (("tactica", "tactic"), ("pierna", "limb"), ("lado", "side"), ("zona", "target"))})
    dimensiones.update({p[1]: "question:" + p[0] for p in voc.get("preguntas", ())})
    resumen_filas, cuentas = [], []
    for titulo, cuerpo in _tablas(r):
        for nombre, valores in cuerpo:
            for c, valor in zip(paquete.competidores, valores):
                base = {"session_key": s["session_key"], **_atleta(c.codigo, paquete)}
                if titulo == "Overview":
                    resumen_filas.append({**base, "metric_key": claves[nombre], "metric": nombre, "value": valor})
                else:
                    cuentas.append({**base, "dimension_key": dimensiones[titulo], "dimension": titulo, "item": str(nombre), "n": valor})
    return resumen_filas, cuentas


CAMPO_DEL_CODEBOOK = {"subcategory": "group", "technique": "action", "action_type": "context", "contact": "outcome"}


def _vocabulario(paquete, mapa, entradas):
    from karlos_core.informe_tecnico import vocabulario
    from karlos_salidas.esquema_libro import identificador
    resultados = dict(vocabulario()["resultados"])
    filas, vistos = [], set()

    def agregar(campo, codigo, etiqueta=None):
        if codigo is None or codigo == "" or (campo, str(codigo)) in vistos:
            return
        vistos.add((campo, str(codigo)))
        filas.append({"field": campo, "code": str(codigo), "label": str(etiqueta if etiqueta is not None else codigo),
                      "points": paquete.reglamento.puntos(str(codigo)) if campo == "score" else None,
                      "order": sum(f["field"] == campo for f in filas) + 1})
    for lado, c in zip(("A", "B"), paquete.competidores):
        agregar("athlete_side", lado, c.etiqueta)
    for c in paquete.competidores:
        agregar("athlete", c.etiqueta)
    agregar("area_term", termino(paquete, "bout.tatami", "Area"))
    agregar("club_term", termino(paquete, "bout.club", "Club"))
    for clave, codigo, *etiqueta in entradas:
        campo = CAMPO_DEL_CODEBOOK.get(clave) or mapa.get(clave) or (
            "q_" + identificador(clave[2:]) if clave.startswith("q:") else clave)
        if campo == "outcome" and not etiqueta:
            etiqueta = [resultados.get(codigo)]
        agregar(campo, codigo, etiqueta[0] if etiqueta else None)
    return filas


NOTA_DEL_METODO = ("The phases are of each athlete: the attack time starts when their foot leaves the floor. Marked: the "
                   "phases keyed in by the evaluator (1 / 2 / 3) in that athlete's pass. Derived: from that athlete's "
                   "annotated actions and the referee stops. A feint not followed by an attack is non-fighting; the "
                   "referee stop ends the attack.")


def _propiedades(paquete, sesiones, eventos, protocolo):
    from karlos_core.tiempo_movimiento import nota_del_metodo
    from karlos_core._build_info import BUILD_COMMIT, BUILD_TIMESTAMP
    return {"file_format": FORMATO, "schema_version": VERSION, "program": programa(),
            "program_build": f"commit:{BUILD_COMMIT} | {BUILD_TIMESTAMP}",
            "exported_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "sport": paquete.id, "protocol_name": (protocolo or {}).get("name"),
            "protocol_version": (protocolo or {}).get("version"), "protocol_hash": (protocolo or {}).get("fingerprint"),
            "time_motion_method": nota_del_metodo(NOTA_DEL_METODO),
            "sessions": str(len(sesiones)), "events": str(eventos)}


def _formato(hoja, columna, fila):
    if hoja == "tt_summary" and columna.nombre == "value":
        clave = fila.get("metric_key") or ""
        return "0.00" if clave == "mean_action_duration_s" else "0.0" if clave == "total_action_time_s" else "0"
    return None


def crear(sesiones, *, force=False):
    from karlos_salidas.tablas_tiempo import tablas as tablas_tm
    sesiones = copy.deepcopy(list(sesiones))
    paquete = catalogo.activo()
    usadas = set()
    for s in sesiones:
        base, n = s["session_key"], 1
        while s["session_key"] in usadas:
            n += 1
            s["session_key"] = f"{base}_{n}"
        usadas.add(s["session_key"])
    entradas = getattr(paquete, "vocabulario", list)()
    esquema, mapa = construir(paquete, sesiones, entradas)
    datos = {h: [] for h in HOJAS}
    for s in sesiones:
        problemas = avisos(s)
        if problemas and not force:
            raise ValueError("\n".join(problemas) + "\nAborting export.")
        datos["bouts"].append(_combate(s, paquete))
        datos["events"].extend(_eventos(s, paquete, mapa))
        datos["rounds"].extend(_rondas(s, paquete))
        datos["phase_marks"].extend(_marcas_de_fase(s, paquete))
        datos["validation"].extend({"session_key": s["session_key"], "issue_n": n, "issue": p} for n, p in enumerate(problemas, 1))
        if analisis_de(s["bout_info"]) != "time_motion":
            resumen, cuentas = _tecnico(s, paquete)
            datos["tt_summary"].extend(resumen)
            datos["tt_counts"].extend(cuentas)
        if analisis_de(s["bout_info"]) != "technical_tactical":
            for hoja, filas in tablas_tm(s, paquete).items():
                datos[hoja].extend(filas)
    protocolo = protocolo_de(paquete)
    if protocolo:
        texto = json.dumps(protocolo, ensure_ascii=False, sort_keys=True, indent=2)
        datos["protocol"] = [{"line_n": n, "json_line": linea} for n, linea in enumerate(texto.splitlines(), 1)]
    datos["about"] = [{"property": k, "value": v} for k, v in _propiedades(paquete, sesiones, len(datos["events"]), protocolo).items()]
    datos["codebook"] = _vocabulario(paquete, mapa, entradas)
    campos = {f["field"] for f in datos["codebook"]}
    datos["dictionary"] = [{"sheet": h, "column": c.nombre, "type": c.tipo, "unit": c.unidad, "origin": c.origen,
                            "description": c.descripcion, "source": c.fuente,
                            "values": "" if c.valores.startswith("codebook: ") and c.valores[10:] not in campos else c.valores}
                           for h, cols in esquema.items() for c in cols]
    wb = Workbook()
    wb.remove(wb.active)
    wb.properties.title = programa()
    wb.properties.creator = programa()
    wb.properties.lastModifiedBy = programa()
    for h, cols in esquema.items():
        ws = wb.create_sheet(h)
        ws.freeze_panes = "A2"
        for j, c in enumerate(cols, 1):
            _celda(ws.cell(1, j), c.nombre)
            ws.cell(1, j).font = Font(bold=True)
        for i, fila in enumerate(datos[h], 2):
            for j, c in enumerate(cols, 1):
                celda = ws.cell(i, j)
                _celda(celda, fila.get(c.nombre), c, _formato(h, c, fila))
                if h == "dictionary" and c.nombre == "description":
                    celda.alignment = Alignment(wrap_text=True, vertical="top")
        for j, c in enumerate(cols, 1):
            ancho = max([len(c.nombre)] + [max(map(len, str(f.get(c.nombre) if f.get(c.nombre) is not None else "").splitlines()), default=0) for f in datos[h]])
            ws.column_dimensions[get_column_letter(j)].width = min(60, max(8, ancho + 2))
        if datos[h]:
            tabla = Table(displayName="tbl_" + h, ref=ws.dimensions)
            tabla.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False, showColumnStripes=False)
            ws.add_table(tabla)
    return wb


def escribir(ruta, anotaciones, **kw):
    force = kw.pop("force", False)
    wb = crear([preparar(anotaciones, **kw)], force=force)
    wb.save(ruta)
    return str(ruta)


class OtroProtocolo(ValueError):
    def __init__(self, ruta, about, protocolo):
        from karlos_core.utils.i18n import I18n
        self.ruta, self.huella = Path(ruta), about.get("protocol_hash", "")
        self.nombre, self.version = about.get("protocol_name", ""), about.get("protocol_version", "")
        self.protocolo = protocolo
        super().__init__(I18n().t("libro.otro_protocolo", nome=Path(ruta).name, protocolo=f"{self.nombre} v{self.version}"))


def tablas(ruta):
    try:
        wb = load_workbook(ruta, data_only=False)
    except Exception as exc:
        raise ValueError("Not a Karlos workbook.") from exc
    try:
        if wb.sheetnames != list(HOJAS):
            raise ValueError("Not a Karlos workbook: invalid sheets.")
        declaracion = {}
        for fila in wb["dictionary"].iter_rows(min_row=2, values_only=True):
            if len(fila) != len(BASE["dictionary"]):
                raise ValueError("Invalid dictionary.")
            h, c, tipo, _unidad, _origen, _desc, _valores, fuente = fila
            if (h, c) in declaracion or tipo not in TIPOS:
                raise ValueError("Invalid dictionary entry.")
            declaracion[h, c] = (tipo, _sin_escape(fuente) if isinstance(fuente, str) else None)
        datos, pares = {}, []
        for h in HOJAS:
            ws = wb[h]
            cab = [c.value for c in ws[1]]
            fijas = [c.nombre for c in BASE[h]]
            if cab[:len(fijas)] != fijas or h != "events" and cab != fijas or len(cab) != len(set(cab)):
                raise ValueError("Not a Karlos workbook: invalid columns.")
            for c in cab:
                pares.append((h, c))
                if (h, c) not in declaracion:
                    raise ValueError("Missing column declaration.")
            for col in BASE[h]:
                if declaracion[h, col.nombre][0] != col.tipo:
                    raise ValueError("Invalid column type.")
            filas = []
            for fila in ws.iter_rows(min_row=2):
                valores = {}
                for c, celda in zip(cab, fila):
                    if celda.data_type == "f":
                        raise ValueError("Formulas are not supported.")
                    valor = celda.value
                    if isinstance(valor, str):
                        valor = _sin_escape(valor)
                    elif isinstance(valor, datetime):
                        valor = valor.isoformat()
                    valores[c] = convertir(valor, declaracion[h, c][0])
                if any(v is not None for v in valores.values()):
                    filas.append(valores)
            datos[h] = filas
        if set(pares) != set(declaracion):
            raise ValueError("Dictionary does not match columns.")
        about = {f["property"]: f["value"] for f in datos["about"]}
        if about.get("file_format") != FORMATO or str(about.get("schema_version", "")).split(".")[0] != VERSION.split(".")[0]:
            raise ValueError("Unsupported workbook format.")
        claves = [f["session_key"] for f in datos["bouts"]]
        if not all(claves) or len(claves) != len(set(claves)):
            raise ValueError("Invalid session keys.")
        for h in HIJAS:
            if any(f["session_key"] not in claves for f in datos[h]):
                raise ValueError("Unknown session key.")
        ids = [(f["session_key"], f["event_id"]) for f in datos["events"]]
        if len(ids) != len(set(ids)) or any(i is None for _k, i in ids):
            raise ValueError("Duplicate event key.")
        return datos, declaracion
    finally:
        wb.close()


def leer(ruta):
    datos, declaracion = tablas(ruta)
    if len(datos["bouts"]) != 1:
        raise ValueError("Only single-session workbooks can be imported.")
    about = {f["property"]: f["value"] for f in datos["about"]}
    protocolo = None
    if datos["protocol"]:
        protocolo = json.loads("\n".join(f["json_line"] or "" for f in sorted(datos["protocol"], key=lambda f: f["line_n"])))
        from karlos_core import identidad
        studio = getattr(identidad.en_marcha(), "studio", None)
        if studio is not None:
            protocolo = studio.comprobar(protocolo)
            if protocolo["fingerprint"] != about.get("protocol_hash"):
                raise ValueError("Protocol hash mismatch.")
    paquete = catalogo.activo()
    if about.get("protocol_hash") and (about.get("sport") != paquete.id or about["protocol_hash"] != huella_de(paquete)):
        raise OtroProtocolo(ruta, about, protocolo)
    from karlos_core.utils.i18n import I18n
    if about.get("sport") and about["sport"] != paquete.id:
        otro = about.get("sport", "")
        nombre = catalogo.paquete(otro).nombre if otro in catalogo.registrados() else otro
        raise ValueError(I18n().t("libro.otro_deporte", nome=Path(ruta).name, deporte=nombre, activo=paquete.nombre))
    if protocolo_de(paquete) and not about.get("protocol_hash"):
        p = protocolo_de(paquete)
        raise ValueError(I18n().t("libro.sin_protocolo", nome=Path(ruta).name, protocolo=f"{p['name']} v{p['version']}"))
    b = datos["bouts"][0]
    info = {k: b[k] for k in ("bout_id",) + CLAVES_BOUT_INFO if b.get(k) is not None}
    if "area" in info:
        info["tatami"] = info.pop("area")
    if info.get("competition_name"):
        info["bout_event"] = info["competition_name"]
    info["analysis"] = b["analysis_mode"] or "complete"
    campos = {v: k for k, v in EXTRAS_COMUNES.items()}
    for (hoja, col), (_tipo, fuente) in declaracion.items():
        if hoja == "events" and fuente:
            campos[col] = fuente
    acciones = []
    for f in sorted(datos["events"], key=lambda f: f["event_id"]):
        extra = {clave: f[col] for col, clave in campos.items() if f.get(col) is not None}
        acciones.append(Annotation(
            athlete=_codigo(f["athlete_side"]), category=f["category"] or "",
            subcategory=f["group"] or f["category"] or "", technique=f["action"] or "",
            level=f["level"] or "", score=f["score"] or "",
            f_start=f["start_frame"], f_end=f["end_frame"], duration_s=f["duration_s"],
            active_play_s=f["active_time_s"], video_file=b["video_file"] or "",
            timestamp=f["recorded_at"] or "", notes=f["notes"] or "", round=f["round"] or 0,
            sport_specific_data=extra))
    asaltos, por_atleta = [], {}
    for f in datos["rounds"]:
        marca = {"asalto": f["round"], "inicio": f["start_frame"], "fin": f["end_frame"]}
        (por_atleta.setdefault(_codigo(f["athlete_side"]), []) if f["athlete_side"] else asaltos).append(marca)
    fases = [{"fotograma": f["start_frame"], "fase": f["state_key"], "atleta": _codigo(f["athlete_side"])}
             for f in sorted(datos["phase_marks"], key=lambda f: f["mark_n"])] or None
    cab = {"bout_info": info, "session_key": b["session_key"], "video": b["video_file"] or "", "fps": b["fps"],
           "fight_start": b["fight_start_frame"], "fight_end": b["fight_end_frame"], "evaluator_id": b["evaluator_id"],
           "occasion": b["occasion"], "asaltos": asaltos, "asaltos_por_atleta": por_atleta, "fases": fases,
           "hueco_s": b["tm_gap_s"], "derivar": bool(b["tm_derive"]), "passed_validation": b["passed_validation"]}
    return cab, acciones


def buscar_video(ruta, cabecera):
    nombre = cabecera.get("video", "")
    if not nombre:
        return ""
    base = Path(ruta).resolve().parent
    for carpeta in (base, base.parent, base.parent / "videos", base / "videos"):
        candidato = carpeta / nombre
        if candidato.is_file():
            return str(candidato)
    for candidato in base.parent.rglob(nombre):
        if candidato.is_file():
            return str(candidato)
    return ""
