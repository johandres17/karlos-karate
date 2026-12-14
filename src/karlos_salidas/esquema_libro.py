from __future__ import annotations

import re
from dataclasses import dataclass, replace

VERSION = "2.0"
FORMATO = "Karlos workbook"
TIPOS = ("integer", "number", "text", "datetime")
ORIGENES = ("recorded", "derived", "metadata")


@dataclass(frozen=True)
class Columna:
    nombre: str
    tipo: str = "text"
    unidad: str = ""
    origen: str = "recorded"
    descripcion: str = ""
    valores: str = ""
    formato: str = "@"
    fuente: str = ""


def _col(nombre, tipo, origen, descripcion, valores="", decimales=2):
    unidad = "s" if nombre.endswith("_s") else "frame" if nombre.endswith("_frame") else "%" if nombre.endswith("_pct") or nombre.startswith("pct_") else ""
    formato = "@"
    if tipo == "integer":
        formato = "0"
    elif tipo == "number":
        formato = "0.0" if unidad == "%" else "0." + "0" * decimales
    if nombre == "fps":
        unidad = "frame/s"
    return Columna(nombre, tipo, unidad, origen, descripcion, valores, formato)


CLAVE = _col("session_key", "text", "metadata", "Identifier of the exported session: the session file name without its extension (video, evaluator, occasion and, for a single-mode session, the analysis mode). Every other sheet refers to bouts through it.", "bouts: session_key")
LADO = _col("athlete_side", "text", "metadata", "Competitor the row belongs to: A is the first competitor ({a}) and B the second ({b}). Empty when the row belongs to the whole bout.", "codebook: athlete_side")
ATLETA = _col("athlete", "text", "metadata", "Label of the competitor in this sport ({a} or {b}), the same as athlete_side written with the sport's term. Empty when the row belongs to the whole bout.", "codebook: athlete")
AMBITO = _col("scope", "text", "derived", "Whether the row summarises one round (round) or the whole bout added over its rounds (bout).", "round, bout")
FUENTE = _col("source", "text", "derived", "Where the phases come from: marked are the phases keyed in by the evaluator for that competitor; derived are the phases computed from that competitor's own records and from the referee stop records of both competitors (from all records when the row has no competitor), by the method described in docs/DATA_FORMATS.md, section Derived time-motion phases.", "marked, derived")
RONDA_TM = "Round summarised by the row; empty when scope is bout. The rounds are those of the rounds sheet: the competitor's own round marks when the session has round marks per competitor (rows without their own round marks are then not written), otherwise the round marks of the bout; a round is summarised only when its start_frame and end_frame are both marked.{asalto_unico}"

ELEGIDO = "{}, as chosen in the bout information. The codebook gives the options the program offers; a session may hold another value, typed or saved by an earlier version."
BOUT_INFO = (
    ("competition_name", "Name of the competition, as typed in the bout information.", ""),
    ("event_phase", ELEGIDO.format("Phase of the event (for example pool or final)"), "event_phase"),
    ("competition_type", ELEGIDO.format("Type of competition"), "competition_type"),
    ("discipline", ELEGIDO.format("Discipline of the bout"), "discipline"),
    ("category_type", ELEGIDO.format("Category of the bout"), "category_type"),
    ("age_category", ELEGIDO.format("Age category of the bout"), "age_category"),
    ("gender", ELEGIDO.format("Gender category of the bout"), "gender"),
    ("weight_category", ELEGIDO.format("Weight category of the bout"), "weight_category"),
    ("pool", "Pool or group of the bout, as typed in the bout information.", ""),
    ("area", "{area} where the bout took place, as entered in the bout information.", ""),
    ("bout_number", "Number of the bout in the competition, as typed in the bout information.", ""),
    ("bout_round", "Round of the competition draw the bout belongs to, as typed in the bout information.", ""),
    ("num_rounds", ELEGIDO.format("Number of rounds of the bout"), "num_rounds"),
    ("round_duration", ELEGIDO.format("Regulation duration of a round"), "round_duration"),
    ("athlete_a_name", "Name of {a}, as typed in the bout information.", ""),
    ("athlete_a_country", "Country of {a}, as entered in the bout information.", ""),
    ("athlete_a_club", "{club} of {a}, as typed in the bout information.", ""),
    ("athlete_a_corner", ELEGIDO.format("Corner or colour assigned to {a}"), "corner"),
    ("athlete_a_guard", ELEGIDO.format("Guard of {a}"), "guard"),
    ("athlete_b_name", "Name of {b}, as typed in the bout information.", ""),
    ("athlete_b_country", "Country of {b}, as entered in the bout information.", ""),
    ("athlete_b_club", "{club} of {b}, as typed in the bout information.", ""),
    ("athlete_b_corner", ELEGIDO.format("Corner or colour assigned to {b}"), "corner"),
    ("athlete_b_guard", ELEGIDO.format("Guard of {b}"), "guard"),
    ("bout_winner", ELEGIDO.format("Winner of the bout"), "athlete"),
    ("bout_ending", ELEGIDO.format("How the bout ended"), "bout_ending"),
    ("evaluator_name", "Name of the evaluator, as typed in the bout information.", ""),
    ("evaluator_institution", "Institution of the evaluator, as typed in the bout information.", ""),
    ("analysis_date", "Date of the analysis, as typed in the bout information (kept as text, not converted to a date).", ""),
)
CLAVES_BOUT_INFO = tuple(n for n, _d, _c in BOUT_INFO)


def _info(desde, hasta):
    nombres = [n for n, _d, _c in BOUT_INFO]
    return tuple(_col(n, "text", "metadata", d, f"codebook: {c}" if c else "")
                 for n, d, c in BOUT_INFO[nombres.index(desde):nombres.index(hasta) + 1])


BASE = {
    "about": (
        _col("property", "text", "metadata", "Name of a property of the workbook.", "file_format, schema_version, program, program_build, exported_at, sport, protocol_name, protocol_version, protocol_hash, time_motion_method, sessions, events"),
        _col("value", "text", "metadata", "Value of the property: exported_at is the export time in ISO 8601 with the UTC offset; {metodo}; sessions and events count the rows of bouts and events; the protocol properties are empty for sports without a protocol."),
    ),
    "bouts": (
        CLAVE,
        _col("bout_id", "text", "metadata", "Bout identifier stored in the bout information, as typed."),
        _col("sport", "text", "metadata", "Identifier of the sport package used to annotate the session.", "{sport}"),
        _col("analysis_mode", "text", "metadata", "Analysis mode of the session: time_motion records only the phases of each competitor; technical_tactical records the actions as events without duration; complete records the actions with their duration.", "time_motion, technical_tactical, complete"),
        _col("evaluator_id", "text", "metadata", "Identifier of the evaluator who made the session, as used in the session file name."),
        _col("occasion", "integer", "metadata", "Occasion of the session: 1 for the first time this evaluator annotated this video, 2 for the second, and so on."),
        _col("video_file", "text", "metadata", "File name of the annotated video, without its folder."),
        _col("fps", "number", "metadata", "Frame rate of the video, in frames per second, used to turn frames into seconds; written with 6 decimals.", decimales=6),
        _col("fight_start_frame", "integer", "recorded", "Video frame marked by the evaluator as the start of the bout."),
        _col("fight_end_frame", "integer", "recorded", "Video frame marked by the evaluator as the end of the bout."),
        _col("fight_duration_s", "number", "derived", "Duration of the bout, |fight_end_frame - fight_start_frame| / fps, rounded to 0.01 s. Empty when the start or the end of the bout is not marked."),
        *_info("competition_name", "round_duration"),
        _col("athlete_a_label", "text", "derived", "Label of the first competitor in this sport ({a}).", "codebook: athlete"),
        *_info("athlete_a_name", "athlete_a_guard"),
        _col("athlete_b_label", "text", "derived", "Label of the second competitor in this sport ({b}).", "codebook: athlete"),
        *_info("athlete_b_name", "analysis_date"),
        _col("n_events", "integer", "derived", "Number of records of the session, that is, its rows in events."),
        _col("points_a_final", "integer", "derived", "Total points of {a}: the sum, over all records of {a}, of the points of their scores ({puntos}){puntos_rival}."),
        _col("points_b_final", "integer", "derived", "Total points of {b}: the sum, over all records of {b}, of the points of their scores ({puntos}){puntos_rival}."),
        _col("active_time_s", "number", "derived", "Effective time of the bout: the bout duration, |fight_end_frame - fight_start_frame| / fps, minus the stopped time, both unrounded (so it can differ by 0.01 s from fight_duration_s - stopped_time_s), never below 0, rounded to 0.01 s. Only for the complete analysis; written as 0 (not empty) when the start or the end of the bout is not marked."),
        _col("stopped_time_s", "number", "derived", "Time stopped by the referee: the referee stop records of both competitors, joined where they overlap, each measured as end_frame - start_frame, and the total divided by fps, or by 30 when the start or the end of the bout is not marked or fight_end_frame is not after fight_start_frame; stops outside the bout are not trimmed. Rounded to 0.01 s. Only for the complete analysis."),
        _col("athlete_a_active_time_s", "number", "derived", "Effective time of {a}: the bout duration, |fight_end_frame - fight_start_frame| / fps, minus the unrounded sum in athlete_a_stopped_time_s, never below 0, rounded to 0.01 s. Only for the complete analysis; written as 0 (not empty) when the start or the end of the bout is not marked."),
        _col("athlete_a_stopped_time_s", "number", "derived", "Sum of duration_s over the referee stop records of {a} in events (an empty duration counts as 0), without joining overlaps, rounded to 0.01 s. Only for the complete analysis."),
        _col("athlete_b_active_time_s", "number", "derived", "Effective time of {b}: the bout duration, |fight_end_frame - fight_start_frame| / fps, minus the unrounded sum in athlete_b_stopped_time_s, never below 0, rounded to 0.01 s. Only for the complete analysis; written as 0 (not empty) when the start or the end of the bout is not marked."),
        _col("athlete_b_stopped_time_s", "number", "derived", "Sum of duration_s over the referee stop records of {b} in events (an empty duration counts as 0), without joining overlaps, rounded to 0.01 s. Only for the complete analysis."),
        _col("passed_validation", "text", "derived", "Whether the session passed the program's review when it was exported: Yes, or No when the session had pending review reasons. Empty when the export path does not compute it.", "Yes, No"),
        _col("tm_gap_s", "number", "metadata", "Time-motion parameter: the longest gap, in seconds, that still joins two actions into one fighting period when the phases are derived from the actions."),
        _col("tm_derive", "integer", "metadata", "Time-motion switch: 1 when the program derives phases from the actions if there are any (complete and time-motion analysis; a time-motion session has no actions, so nothing is derived), 0 for the technical-tactical analysis, where actions have no duration.", "0, 1"),
    ),
    "events": (
        CLAVE,
        _col("event_id", "integer", "derived", "Position of the record in the session, from 1, after ordering by start_frame and end_frame (records with equal frames keep the order in which they were recorded). In a session made only of phases the order is by competitor, round and frame."),
        _col("round", "integer", "recorded", "Round in which the record was made, as stored with the record. Empty when the record has no round."),
        _col("period", "text", "derived", "{period}", "{period_values}"),
        _col("start_frame", "integer", "recorded", "First video frame of the record."),
        _col("end_frame", "integer", "recorded", "Last video frame of the record; equal to start_frame for a record without duration."),
        _col("start_s", "number", "derived", "Time of the first frame of the record, in seconds from the first frame of the video (start_frame / fps), rounded to 0.01 s."),
        _col("duration_s", "number", "recorded", "Duration of the record, in seconds, as stored with the record. Empty where the analysis records the event without duration (technical-tactical analysis){faltas_duracion}."),
        _col("active_time_s", "number", "derived", "Effective time of the competitor at the start of the record: the frames from fight_start_frame (or, when the start is not marked, from the earliest start_frame of the session) up to start_frame, start_frame itself not included, minus the frames of that span covered by that competitor's referee stop records, divided by fps and rounded to 0.01 s; 0 for a record that starts before that first frame. A referee stop record covers start_frame to end_frame - 1, that is end_frame - start_frame frames; in the time-motion analysis that competitor's stoppage phase records also count, and cover start_frame to end_frame. Overlapping stops are counted once. Empty in the technical-tactical analysis."),
        LADO,
        ATLETA,
        _col("category", "text", "recorded", "Category of the record in the sport's tree (for example an attack, a defence, a referee stop or a phase). Referee stop records are those with the category REFEREE STOP and phase records those with the category PHASE; the other descriptions use these names.", "codebook: category"),
        _col("group", "text", "recorded", "Group of the record inside its category. Empty when the group is the same as the category.", "codebook: group"),
        _col("action", "text", "recorded", "Technique or action recorded; for a phase record, the phase key; for a referee stop, the stop.", "codebook: action"),
        _col("level", "text", "derived", "Level, zone or limb of the action as written for analysis: the stored value, or, when the stored value combines several answers separated by ' | ', only its level (or limb) part.", "codebook: level"),
        _col("stance", "text", "recorded", "Stance, guard side or leg of the action, as recorded.", "codebook: stance"),
        _col("context", "text", "recorded", "Tactical context of the action (for example direct, counter or anticipation), as recorded.", "codebook: context"),
        _col("outcome", "text", "recorded", "Outcome of the action as judged by the evaluator, as recorded.", "codebook: outcome"),
        _col("sanction", "text", "recorded", "Prohibited act stored with the record, as recorded.", "codebook: sanction"),
        _col("reason", "text", "recorded", "Reason why an action could not be identified, as recorded.", "codebook: reason"),
        _col("score", "text", "recorded", "Score code stored with the record, written as stored (NONE means no score).", "codebook: score"),
        _col("points", "integer", "derived", "Points of the score of this record in this sport: {puntos} (the points column of the codebook field score)."),
        _col("points_a", "integer", "derived", "Points of {a} accumulated before this record, adding the points of the scores of {a}'s earlier records in event_id order."),
        _col("points_b", "integer", "derived", "Points of {b} accumulated before this record, adding the points of the scores of {b}'s earlier records in event_id order."),
        _col("lead", "integer", "derived", "Lead of the competitor who made this record, before it: points_a - points_b for a record of {a}, points_b - points_a for a record of {b}, and 0 for a record of neither."),
        _col("sanctions_a", "integer", "derived", "Number of earlier records of {a} (in event_id order) that this sport counts as a sanction: {sancion}.{sancion_nota}"),
        _col("sanctions_b", "integer", "derived", "Number of earlier records of {b} (in event_id order) that this sport counts as a sanction: {sancion}.{sancion_nota}"),
        _col("notes", "text", "recorded", "Free note typed by the evaluator for the record, kept exactly as typed."),
        _col("recorded_at", "datetime", "recorded", "Date and time when the record was made, in ISO 8601, kept as text."),
    ),
    "rounds": (
        CLAVE,
        _col("athlete_side", "text", "recorded", "Competitor whose round marks these are (A or B) when rounds are marked per competitor; empty for the round marks of the bout.", "codebook: athlete_side"),
        _col("athlete", "text", "recorded", "Label of that competitor in this sport; empty for the round marks of the bout.", "codebook: athlete"),
        _col("round", "integer", "recorded", "Number of the round, from 1."),
        _col("start_frame", "integer", "recorded", "Video frame marked as the start of the round; empty when not marked."),
        _col("end_frame", "integer", "recorded", "Video frame marked as the end of the round; empty while the round is open or not marked."),
        _col("start_s", "number", "derived", "Start of the round, start_frame / fps, rounded to 0.01 s."),
        _col("end_s", "number", "derived", "End of the round, end_frame / fps, rounded to 0.01 s."),
        _col("duration_s", "number", "derived", "Duration of the round counting both marked frames, (end_frame - start_frame + 1) / fps, rounded to 0.01 s."),
    ),
    "phase_marks": (
        CLAVE,
        _col("athlete_side", "text", "recorded", "Competitor who was in the phase that starts at this mark (A or B); empty when the phases are of the bout.", "codebook: athlete_side"),
        _col("athlete", "text", "recorded", "Label of that competitor in this sport; empty when the phases are of the bout.", "codebook: athlete"),
        _col("mark_n", "integer", "recorded", "Position of the mark in the session's list of phase marks, from 1."),
        _col("start_frame", "integer", "recorded", "Video frame where the evaluator marked the start of the phase."),
        _col("state_key", "text", "recorded", "Internal key of the phase that starts at this mark.", "codebook: state_key"),
        _col("state", "text", "derived", "Label of that phase in this sport (the label column of the codebook field state_key)."),
    ),
    "tm_rounds": (
        CLAVE, LADO, ATLETA, AMBITO,
        _col("round", "integer", "derived", RONDA_TM),
        FUENTE,
        _col("round_s", "number", "derived", "Duration of the round, (end_frame - start_frame + 1) / fps from the marks of the round (see round), or the sum over the rounds for scope bout, rounded to 0.01 s."),
        _col("fighting_periods", "integer", "derived", "Number of intervals in the fighting phase. For derived phases an interval joins the actions that follow each other within bouts.tm_gap_s (see the method in docs/DATA_FORMATS.md), and an interval cut by a referee stop or by unobservable time counts as two; for marked phases they are the intervals as keyed in, without joining."),
        _col("mean_fighting_period_s", "number", "derived", "Mean duration of the fighting intervals, each (end - start + 1) / fps, rounded to 0.01 s; 0 when there is none; for scope bout, the mean of the rounds weighted by their number of periods, from unrounded values."),
        _col("without_phase_s", "number", "derived", "Time of the round not covered by any phase (for marked phases, the frames from the start of the round to the first phase mark when no phase is in force at the start), or the sum over the rounds for scope bout, rounded to 0.01 s."),
        _col("agreement_pct", "number", "derived", "Percentage of the compared frames where the marked and the derived phase are the same, rounded to 0.1. Only on round rows when both sources exist."),
        _col("frames_compared", "integer", "derived", "Number of frames of the round that have a phase in both the marked and the derived phases: the frames over which agreement_pct is computed."),
        _col("marked_intervals_total_s", "number", "derived", "Sum of the unrounded durations of the marked phase intervals of the round (see tm_intervals), rounded to 0.01 s. Only on marked round rows."),
        _col("pause_after_s", "number", "derived", "Pause between the end of this round and the start of the next one, (next start_frame - end_frame - 1) / fps, rounded to 0.01 s. Only on marked round rows whose end and next round's start are marked; empty when the next round starts on the frame right after this one."),
    ),
    "tm_states": (
        CLAVE, LADO, ATLETA, AMBITO,
        _col("round", "integer", "derived", RONDA_TM),
        FUENTE,
        _col("state_key", "text", "derived", "Internal key of the phase.", "codebook: state_key"),
        _col("state", "text", "derived", "Label of the phase in this sport (the label column of the codebook field state_key)."),
        _col("time_s", "number", "derived", "Time spent in the phase during the round, frames in the phase / fps, or the sum over the rounds for scope bout, rounded to 0.01 s."),
        _col("pct_of_round", "number", "derived", "time_s as a percentage of round_s in tm_rounds, computed from the unrounded times and rounded to 0.1."),
        _col("pct_of_observed", "number", "derived", "{observado}"),
    ),
    "tm_intervals": (
        CLAVE, LADO, ATLETA,
        _col("round", "integer", "derived", "Round the interval belongs to, from the same round marks as tm_rounds.round; intervals are cut at the round limits."),
        _col("interval_n", "integer", "derived", "Position of the marked interval inside its round, from 1. The sheet lists only the phase intervals keyed in by the evaluator, never the derived ones."),
        _col("state_key", "text", "derived", "Internal key of the phase of the interval.", "codebook: state_key"),
        _col("state", "text", "derived", "Label of that phase in this sport (the label column of the codebook field state_key)."),
        _col("start_frame", "integer", "derived", "First video frame of the interval."),
        _col("end_frame", "integer", "derived", "Last video frame of the interval."),
        _col("start_s", "number", "derived", "Start of the interval, start_frame / fps, rounded to 0.01 s."),
        _col("end_s", "number", "derived", "End of the interval, end_frame / fps, rounded to 0.01 s."),
        _col("duration_s", "number", "derived", "Duration of the interval, (end_frame - start_frame + 1) / fps, rounded to 0.01 s."),
    ),
    "tt_summary": (
        CLAVE, LADO, ATLETA,
        _col("metric_key", "text", "derived", "Stable key of the metric.", "{metricas}"),
        _col("metric", "text", "derived", "Name of the metric in this sport."),
        _col("value", "number", "derived", "{tt_valor}"),
    ),
    "tt_counts": (
        CLAVE, LADO, ATLETA,
        _col("dimension_key", "text", "derived", "Stable key of what is counted.", "tactic, category, technique, limb, side, target, outcome, prohibited_act, round, referee_stop, question:<id>"),
        _col("dimension", "text", "derived", "Title of that dimension in this sport."),
        _col("item", "text", "derived", "Value counted inside the dimension, taken from the columns of events: category for category, action for technique, context for tactic, stance for limb, the column whose dictionary.source is q:Sidedness for side, target for target, the label of the outcome (label column of the codebook field outcome) for outcome, sanction for prohibited_act, the column whose dictionary.source is q:<id> for question:<id>, Round <n> from round (No round when round is empty) for round, and action (Stop when action is empty) for referee_stop."),
        _col("n", "integer", "derived", "{tt_n}"),
    ),
    "validation": (
        CLAVE,
        _col("issue_n", "integer", "derived", "Position of the warning, from 1."),
        _col("issue", "text", "derived", "Warning found when the export was forced although the session did not pass the export checks."),
    ),
    "dictionary": (
        _col("sheet", "text", "metadata", "Sheet of the workbook."),
        _col("column", "text", "metadata", "Column of that sheet."),
        _col("type", "text", "metadata", "Type of the values of the column.", "integer, number, text, datetime"),
        _col("unit", "text", "metadata", "Unit of the values of the column; empty when it has none."),
        _col("origin", "text", "metadata", "recorded: kept as the evaluator recorded it; derived: computed by the program from recorded data; metadata: describes the session or the file.", "recorded, derived, metadata"),
        _col("description", "text", "metadata", "What the column holds, how it is measured and how it is obtained."),
        _col("values", "text", "metadata", "Possible values when they are few and fixed, or codebook: <field> when they are the codes of that codebook field."),
        _col("source", "text", "metadata", "For a sport-specific column of events, the field key as the sport defines it (questions start with q:); the program reads that column back into that field."),
    ),
    "codebook": (
        _col("field", "text", "metadata", "Codebook field: the name that dictionary.values cites as codebook: <field> for the columns that hold its codes. Two fields are terms rather than columns: area_term and club_term give this sport's word for the competition area and for the club."),
        _col("code", "text", "metadata", "Code as it is written in the data."),
        _col("label", "text", "metadata", "Label of the code in this sport; the same as the code when the sport has no other label for it."),
        _col("points", "integer", "metadata", "Points of a score code in this sport; empty for other fields."),
        _col("order", "integer", "metadata", "Position of the code inside its field, from 1, in the order in which the sport package lists its vocabulary."),
    ),
    "protocol": (
        _col("line_n", "integer", "metadata", "Line number of the protocol text, from 1."),
        _col("json_line", "text", "metadata", "One line of the custom protocol in canonical JSON (keys sorted, two-space indentation). Empty sheet for the built-in sports."),
    ),
}
HOJAS = tuple(BASE)
HIJAS = tuple(h for h in HOJAS if BASE[h][0].nombre == "session_key" and h != "bouts")
EXTRAS_COMUNES = {"stance": "stance", "action_type": "context", "contact": "outcome", "sanction": "sanction", "reason": "reason"}
DESCRIPCION_FIJAS = {
    "base_technique": "Technique chosen in the sport's tree before the stance turned it into the action written in action, as recorded.",
    "follow_up": "Follow-up technique chained after the action, as stored with the record.",
    "target": "Target zone of the action, as recorded.",
    "limb": "Limb used for the action, as recorded.",
}


def identificador(clave):
    return re.sub(r"[^a-z0-9]+", "_", clave.lower()).strip("_") or "field"


def termino(paquete, clave, defecto):
    from karlos_core.utils.i18n import I18n
    entrada = paquete.textos().get(clave) or I18n._STRINGS.get(clave) or {}
    return entrada.get("en") or defecto


def preguntas_del_paquete(paquete):
    return {"q:" + ident: titulo for ident, titulo, _o in getattr(paquete, "preguntas", lambda: ())()}


def campos_del_paquete(paquete, vocabulario=None):
    from karlos_core.vocabulario import campos_grabables
    if vocabulario is None:
        vocabulario = getattr(paquete, "vocabulario", list)()
    claves = [k for k in campos_grabables(vocabulario) if k not in EXTRAS_COMUNES]
    return claves + [k for k in preguntas_del_paquete(paquete) if k not in claves]


def _tramos(reglamento):
    limite = reglamento.duracion_s + reglamento.duracion_s / reglamento.asaltos + 60
    tramos = []
    for k in range(int(limite * 4) + 1):
        t = k / 4
        valor = reglamento.fase(t)
        punto = t > 0 and valor not in (reglamento.fase(t - 1e-6), reglamento.fase(t + 1e-6))
        if punto or not tramos or tramos[-1][3] or tramos[-1][0] != valor:
            desde = tramos[-1][1] if tramos and tramos[-1][3] else t
            tramos.append([valor, desde, None, punto])
    for actual, siguiente in zip(tramos, tramos[1:]):
        actual[2] = actual[1] if actual[3] else siguiente[1]
    return tramos


def _texto_de_tramos(tramos):
    partes = []
    for i, (valor, desde, hasta, punto) in enumerate(tramos):
        tras_punto = i > 0 and tramos[i - 1][3]
        if punto:
            partes.append(f"{valor} at exactly {desde:g} s")
            continue
        inicio = f"above {desde:g} s" if tras_punto else f"from {desde:g} s"
        fin = f" to less than {hasta:g} s" if hasta is not None else "" if tras_punto else " on"
        partes.append(f"{valor} {inicio}{fin}")
    return "; ".join(partes)


def periodos(paquete):
    reglamento = paquete.reglamento
    tramos = _tramos(reglamento)
    vistos = list(dict.fromkeys(v for v, *_x in tramos))
    segmentos = _texto_de_tramos(tramos)
    if reglamento.asaltos > 1:
        asalto_s = reglamento.duracion_s / reglamento.asaltos
        texto = ("Round of the record: Round_<n> for a record stored with round n, in any analysis mode; "
                 "Outside_rounds for a record stored without round when another record of the session has one; "
                 f"otherwise the round given by the sport's rules from the unrounded active_time_s, where each round lasts "
                 f"{asalto_s:g} s of effective time ({segmentos}). In the technical-tactical analysis, records "
                 "without round are empty when no record of the session has a round.")
        valores = list(dict.fromkeys([f"Round_{n}" for n in range(1, reglamento.asaltos + 1)] + vistos + ["Outside_rounds"]))
        return texto, ", ".join(valores)
    texto = ("Segment of effective time in which the record starts, given by the sport's rules from the unrounded active_time_s: "
             f"{segmentos} (regulation time {reglamento.duracion_s:g} s). The round stored with the record is not "
             "used. Empty in the technical-tactical analysis.")
    return texto, ", ".join(vistos)


def _lista(textos, y="and"):
    textos = list(textos)
    return textos[0] if len(textos) == 1 else ", ".join(textos[:-1]) + f" {y} " + textos[-1]


def terminos_del_deporte(paquete, vocabulario):
    from karlos_core.informe_tecnico import vocabulario as informe
    from karlos_core.tiempo_movimiento import estados_activos
    voc = informe()
    con_puntos = [p for p in paquete.reglamento.puntuaciones if p.puntos]
    puntos = (_lista([f"{p.codigo} {p.puntos}" for p in con_puntos]) + "; any other score gives 0, a score written "
              "as its label counts like its code, and codes and labels are compared ignoring case"
              ) if con_puntos else "no score gives points in this sport, so it is 0"
    rival = voc["puntos_de_sancion"]
    puntos_rival = (f"; in this sport this includes the referee stop records that carry a score ({rival.lower()})"
                    if rival else "")
    describir = getattr(paquete, "descripcion_de_sancion", None)
    sancion = describir() if describir else "as the sport package defines it"
    sancion_nota = ""
    if "penalty records" in sancion:
        sancion_nota = (" Penalty records are those with the category PENALTY, and a record has a linked prohibited "
                        "act when its sanction column is not empty.")
    elif "category followed by the action" in sancion:
        sancion_nota = " The category and the action are joined with one space before the search."
    elif "except the automatic records" in sancion:
        sancion_nota = (" A record is one of those automatic records when its action is one of those labels, ignoring "
                        "case and surrounding spaces.")
    asalto_unico = (" In this sport, which has one round, when no round has both marks, the bout from "
                    "fight_start_frame to fight_end_frame (both marked, the end after the start) is round 1."
                    if paquete.reglamento.asaltos <= 1 else "")
    metodo = ("time_motion_method is this sport's description of how the time-motion phases are defined and marked"
              if (paquete.tiempo_movimiento() or {}).get("method_note") else
              "time_motion_method is the program's default description of the time-motion phases, because this "
              "sport has none of its own")
    faltas = ("; penalty records are stored with 0 in every analysis mode"
              if ("category", "PENALTY") in {(c, v) for c, v, *_x in vocabulario} else "")
    metricas = ["actions"] + [k for c, k in (("puntuadas", "scored_actions"), ("puntos", "points"),
                                              ("puntos_de_sancion", "sanction_points"), ("sanciones", "sanctions")) if voc[c]]
    valor = ["actions counts the competitor's records other than phases and referee stops"]
    if voc["puntuadas"]:
        valor.append("scored_actions those of them whose score gives points")
    if voc["puntos"]:
        valor.append("points the points of their scores")
    if rival:
        valor.append("sanction_points the points of the competitor's referee stop records that carry a score")
    if voc["sanciones"]:
        donde = "among those records and the competitor's referee stop records" if voc["sanciones_en_paradas"] else "among those records"
        valor.append(f"sanctions the number of records, {donde}, that this sport counts as a sanction ({sancion})")
    valor.append("mean_action_duration_s and total_action_time_s the mean and the total stored duration_s of those "
                 "records (an empty duration counts as 0, and both are 0 when there are none), rounded to 0.01 s and "
                 "0.1 s, not in the technical-tactical analysis")
    n = ("Number of the competitor's records other than phases and referee stops that have that value. Records "
         "without a value for the dimension are not counted, except for category and technique, where an empty "
         "value is counted under an empty item, and for round, where records without a round count as No round. "
         "For referee_stop, the number of the competitor's referee stop records with that action")
    if rival:
        n += f", leaving out those that carry a score ({rival.lower()})"
    n += (". Each item counted for one competitor also has a row for the other competitor, with 0 when that "
          "competitor has none")
    observado = ("time_s as a percentage of the observable time (round_s minus the time in the unobservable phase), "
                 "computed from the unrounded times and rounded to 0.1; 0 when there is no observable time; empty "
                 "for the unobservable phase itself." if "unobservable" in estados_activos()
                 else "Empty: this sport has no unobservable phase, so no observable time is computed.")
    return {"puntos": puntos, "puntos_rival": puntos_rival, "sancion": sancion, "metodo": metodo,
            "faltas_duracion": faltas, "metricas": ", ".join(metricas + ["mean_action_duration_s", "total_action_time_s"]),
            "tt_valor": "Value of the metric for the competitor over the session: " + "; ".join(valor) + ".",
            "tt_n": n + ".", "observado": observado, "sancion_nota": sancion_nota, "asalto_unico": asalto_unico}


def construir(paquete, sesiones, vocabulario=None):
    if vocabulario is None:
        vocabulario = getattr(paquete, "vocabulario", list)()
    a, b = (c.etiqueta for c in paquete.competidores)
    periodo, valores_periodo = periodos(paquete)
    terminos = {"a": a, "b": b, "sport": paquete.id, "area": termino(paquete, "bout.tatami", "Area"),
                "club": termino(paquete, "bout.club", "Club"), "period": periodo, "period_values": valores_periodo,
                **terminos_del_deporte(paquete, vocabulario)}
    esquema = {h: tuple(replace(c, descripcion=c.descripcion.format(**terminos), valores=c.valores.format(**terminos))
                        for c in cols) for h, cols in BASE.items()}
    preguntas = preguntas_del_paquete(paquete)
    claves = campos_del_paquete(paquete, vocabulario)
    heredadas = sorted({k for s in sesiones for a in s["annotations"] for k, v in a.sport_specific_data.items()
                        if v not in ("", None) and k not in EXTRAS_COMUNES and k not in claves and k != "sequence_id"})
    mapa = dict(EXTRAS_COMUNES)
    usadas = {c.nombre for c in BASE["events"]}
    extras = []
    for clave in claves + heredadas:
        base = "q_" + identificador(clave[2:]) if clave.startswith("q:") else identificador(clave)
        nombre, n = base, 1
        while nombre in usadas:
            n += 1
            nombre = f"{base}_{n}"
        usadas.add(nombre)
        mapa[clave] = nombre
        if clave.startswith("q:"):
            descripcion = f"Answer to the question “{preguntas.get(clave, clave[2:])}” of this sport, as recorded."
            valores = "codebook: " + nombre
        elif clave in DESCRIPCION_FIJAS:
            descripcion = DESCRIPCION_FIJAS[clave]
            valores = "codebook: " + nombre
        else:
            descripcion = f"Field “{clave}” stored with the records by an earlier version of the program, as recorded."
            valores = ""
        extras.append(Columna(nombre, descripcion=descripcion, valores=valores, fuente=clave))
    esquema["events"] = esquema["events"] + tuple(extras)
    return esquema, mapa
