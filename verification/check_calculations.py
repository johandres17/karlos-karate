from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
STOP = "REFEREE STOP"
PHASE = "PHASE"
PENALTY = "PENALTY"
KNOWN_STATES = ("fighting", "non_fighting", "stoppage", "unobservable")
ACTION_CATEGORIES = {"ATTACK", "DEFENSE", "TACTICS", "UNIDENTIFIED"}
BRIDGE = "Feint"
VIDEO_FAULT = "VideoFault"
DIMENSIONS = {"tactic": "context", "category": "category", "technique": "action", "limb": "stance",
              "target": "target", "outcome": "outcome", "prohibited_act": "sanction"}
SHOWN = 20


def sheets_of(path: Path) -> dict[str, list[dict]]:
    wb = load_workbook(path, read_only=True, data_only=False)
    out = {}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        header = list(rows[0]) if rows else []
        out[ws.title] = [dict(zip(header, row)) for row in rows[1:] if any(v is not None for v in row)]
    wb.close()
    return out


def merge(spans, gap: int = 0) -> list[list[int]]:
    out: list[list[int]] = []
    for a, b in sorted((int(a), int(b)) for a, b in spans if b >= a):
        if out and a - out[-1][1] <= gap + 1:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def overlap_merge(spans) -> list[list[int]]:
    out: list[list[int]] = []
    for a, b in sorted((int(a), int(b)) for a, b in spans):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def clip(spans, first: int, last: int) -> list[list[int]]:
    return [[max(a, first), min(b, last)] for a, b in spans if min(b, last) >= max(a, first)]


def minus(spans, holes) -> list[list[int]]:
    out = []
    for a, b in spans:
        pieces = [(a, b)]
        for c, d in holes:
            kept = []
            for x, y in pieces:
                if d < x or c > y:
                    kept.append((x, y))
                    continue
                if c > x:
                    kept.append((x, c - 1))
                if d < y:
                    kept.append((d + 1, y))
            pieces = kept
        out.extend([x, y] for x, y in pieces)
    return sorted(out)


def free_time(spans, first: int, last: int) -> list[list[int]]:
    out, cursor = [], first
    for a, b in sorted(spans):
        if a > cursor:
            out.append([cursor, a - 1])
        cursor = max(cursor, b + 1)
    if cursor <= last:
        out.append([cursor, last])
    return out


def quoted(text: str) -> list[str]:
    return re.findall(r"“(.*?)”", text)


class Rules:
    def __init__(self, sheets: dict):
        self.problems: list[str] = []
        self.dictionary = {(r["sheet"], r["column"]): r for r in sheets["dictionary"]}
        self.codebook = defaultdict(list)
        for r in sorted(sheets["codebook"], key=lambda r: (r["field"], r["order"] or 0)):
            self.codebook[r["field"]].append(r)
        self.about = {r["property"]: r["value"] for r in sheets["about"]}
        self.points_of = {}
        for r in self.codebook.get("score", []):
            self.points_of[str(r["code"]).upper()] = int(r["points"] or 0)
        for r in self.codebook.get("score", []):
            self.points_of.setdefault(str(r["label"]).upper(), int(r["points"] or 0))
        self.label = {field: {r["code"]: r["label"] for r in rows} for field, rows in self.codebook.items()}
        self.states = [r["code"] for r in self.codebook.get("state_key", [])]
        self.source = {r["column"]: r["source"] for (sheet, _c), r in self.dictionary.items()
                       if sheet == "events" and r.get("source")}
        self.period = self.description("events", "period")
        self.multi_round = self.period.startswith("Round of the record")
        self.segments = []
        number = r"(\d+(?:\.\d+)?)"
        for m in re.finditer(rf"(\w+) (?:from {number} s to less than {number} s|at exactly {number} s|"
                             rf"above {number} s|from {number} s on)", self.period):
            name, *limits = m.groups()
            self.segments.append((name, *(None if x is None else float(x) for x in limits)))
        if not self.segments:
            self.problems.append("events.period: no segment of effective time could be read")
        rule = self.description("events", "sanctions_a")
        self.sanction_rule = rule.split("counts as a sanction: ", 1)[-1]
        self.sanction = self.parse_sanction(self.sanction_rule)
        value = self.description("tt_summary", "value")
        self.sanctions_with_stops = "among those records and the competitor's referee stop records" in value
        self.metrics = [m.strip() for m in str((self.dictionary.get(("tt_summary", "metric_key")) or {}).get(
            "values") or "").split(",") if m.strip()]
        self.stops_with_score_apart = "leaving out those that carry a score" in self.description("tt_counts", "n")
        stopped = self.description("bouts", "stopped_time_s")
        fallback = re.search(r"or by (\d+(?:\.\d+)?) when the start or the end of the bout is not marked", stopped)
        self.fallback_rate = float(fallback.group(1)) if fallback else None
        if self.fallback_rate is None:
            self.problems.append("bouts.stopped_time_s: the rate used without bout marks could not be read")
        self.protocol = None
        lines = sorted(sheets.get("protocol", []), key=lambda r: r["line_n"] or 0)
        if lines:
            self.protocol = json.loads("\n".join(r["json_line"] or "" for r in lines))

    def description(self, sheet: str, column: str) -> str:
        return str((self.dictionary.get((sheet, column)) or {}).get("description") or "")

    def parse_sanction(self, rule: str):
        tests = []
        if rule.startswith("none"):
            return lambda row: False
        if "penalty records" in rule:
            tests.append(lambda row: row["category"] == PENALTY)
        if "actions stored with a linked prohibited act" in rule:
            tests.append(lambda row: bool(row.get("sanction")))
        m = re.search(r"records whose category or action contains (.*?) \(ignoring case\)", rule)
        if m:
            words = [w.lower() for w in quoted(m.group(1))]
            tests.append(lambda row: any(w in str(row["category"] or "").lower()
                                         or w in str(row["action"] or "").lower() for w in words))
        m = re.search(r"records whose category followed by the action contains (.*?) \(ignoring case\)", rule)
        if m:
            marks = [w.lower() for w in quoted(m.group(1))]
            tests.append(lambda row: any(w in f"{row['category'] or ''} {row['action'] or ''}".lower()
                                         for w in marks))
        m = re.search(r"referee stop records whose action contains “(.*?)” \(ignoring case\)(.*)", rule)
        if m:
            word, rest = m.group(1).lower(), m.group(2)
            excluded = {w.strip().lower() for w in quoted(rest)} if "except" in rest else set()
            tests.append(lambda row: row["category"] == STOP and word in str(row["action"] or "").lower()
                         and str(row["action"] or "").strip().lower() not in excluded)
        if not tests:
            self.problems.append(f"events.sanctions_a: rule not understood: {rule!r}")
        return lambda row: any(test(row) for test in tests)

    def points(self, score) -> int:
        return self.points_of.get(str(score or "").upper(), 0)

    def segment(self, seconds: float) -> str:
        for name, low, high, exact, above, onward in self.segments:
            if low is not None and low <= seconds < high:
                return name
            if exact is not None and seconds == exact:
                return name
            if above is not None and seconds > above:
                return name
            if onward is not None and seconds >= onward:
                return name
        return ""


class Tally:
    def __init__(self):
        self.checks = 0
        self.reproduced = 0
        self.by_column: Counter = Counter()
        self.differences: list = []

    def compare(self, where: str, column: str, program, independent, tolerance: float | None = None) -> None:
        if program is None or independent is None or isinstance(program, str) or isinstance(independent, str):
            same = program == independent
        elif tolerance is None:
            same = float(program) == float(independent)
        else:
            same = abs(float(program) - float(independent)) <= tolerance
        self.checks += 1
        self.reproduced += same
        self.by_column[column] += 1
        if not same:
            self.differences.append((where, column, program, independent))

    def missing(self, where: str, what: str) -> None:
        self.checks += 1
        self.by_column["rows"] += 1
        self.differences.append((where, "row", what, None))

    def as_dict(self) -> dict:
        return {"checks": self.checks, "reproduced": self.reproduced, "by_column": dict(self.by_column),
                "differences": [list(map(str, d)) for d in self.differences[:SHOWN]]}


def two(value):
    return None if value is None else round(value, 2)


def side_key(row) -> str:
    return row.get("athlete_side") or ""


def effective_times(events: list[dict], bout: dict, mode: str) -> dict[int, float]:
    fps = bout["fps"] or 30.0
    base = bout["fight_start_frame"]
    if base is None:
        base = min((r["start_frame"] for r in events), default=0)
    raw = defaultdict(list)
    for r in events:
        if r["category"] == STOP:
            raw[side_key(r)].append((r["start_frame"], r["end_frame"]))
        elif mode == "time_motion" and r["category"] == PHASE and r["action"] == "stoppage":
            raw[side_key(r)].append((r["start_frame"], r["end_frame"] + 1))
    stops = {side: overlap_merge(spans) for side, spans in raw.items()}
    out = {}
    for r in events:
        until = max(base, r["start_frame"])
        stopped = sum(max(0, min(b, until) - max(a, base)) for a, b in stops.get(side_key(r), []))
        out[r["event_id"]] = max(0.0, (until - base - stopped) / fps)
    return out


def check_events(rules: Rules, bout: dict, events: list[dict], tally: Tally) -> None:
    mode = bout["analysis_mode"]
    fps = bout["fps"] or 30.0
    active = effective_times(events, bout, mode)
    with_rounds = rules.multi_round and any(r["round"] for r in events)
    points = {"A": 0, "B": 0}
    sanctions = {"A": 0, "B": 0}
    for r in sorted(events, key=lambda r: r["event_id"]):
        where = f"{bout['session_key']} event {r['event_id']}"
        tally.compare(where, "start_s", r["start_s"], round(r["start_frame"] / fps, 2), 0.006)
        if mode == "technical_tactical":
            tally.compare(where, "active_time_s", r["active_time_s"], None)
        else:
            tally.compare(where, "active_time_s", r["active_time_s"], round(active[r["event_id"]], 2), 0.006)
        if rules.multi_round and r["round"]:
            period = f"Round_{r['round']}"
        elif with_rounds:
            period = "Outside_rounds"
        elif mode == "technical_tactical":
            period = None
        else:
            period = rules.segment(active[r["event_id"]])
        tally.compare(where, "period", r["period"], period)
        tally.compare(where, "points", r["points"], rules.points(r["score"]))
        tally.compare(where, "points_a", r["points_a"], points["A"])
        tally.compare(where, "points_b", r["points_b"], points["B"])
        own = r["athlete_side"]
        lead = points["A"] - points["B"] if own == "A" else points["B"] - points["A"] if own == "B" else 0
        tally.compare(where, "lead", r["lead"], lead)
        tally.compare(where, "sanctions_a", r["sanctions_a"], sanctions["A"])
        tally.compare(where, "sanctions_b", r["sanctions_b"], sanctions["B"])
        if own in points:
            points[own] += rules.points(r["score"])
            sanctions[own] += bool(rules.sanction(r))


def check_bout(rules: Rules, bout: dict, events: list[dict], tally: Tally) -> None:
    where = bout["session_key"]
    fps = bout["fps"] or 30.0
    first, last = bout["fight_start_frame"], bout["fight_end_frame"]
    duration = abs(last - first) / fps if first is not None and last is not None else None
    tally.compare(where, "fight_duration_s", bout["fight_duration_s"], two(duration), 0.006)
    tally.compare(where, "n_events", bout["n_events"], len(events))
    for side in ("a", "b"):
        total = sum(rules.points(r["score"]) for r in events if r["athlete_side"] == side.upper())
        tally.compare(where, f"points_{side}_final", bout[f"points_{side}_final"], total)
    tally.compare(where, "tm_derive", bout["tm_derive"], int(bout["analysis_mode"] != "technical_tactical"))
    names = ("stopped_time_s", "active_time_s", "athlete_a_stopped_time_s", "athlete_a_active_time_s",
             "athlete_b_stopped_time_s", "athlete_b_active_time_s")
    if bout["analysis_mode"] != "complete":
        for name in names:
            tally.compare(where, name, bout[name], None)
        return
    seconds = duration
    marked = first is not None and last is not None and seconds and last - first > 0
    rate = (last - first) / seconds if marked else rules.fallback_rate
    joined = overlap_merge((r["start_frame"], r["end_frame"]) for r in events if r["category"] == STOP)
    stopped = sum(b - a for a, b in joined) / rate if rate else 0.0
    tally.compare(where, "stopped_time_s", bout["stopped_time_s"], round(stopped, 2), 0.006)
    tally.compare(where, "active_time_s", bout["active_time_s"], round(max(0.0, (seconds or 0.0) - stopped), 2),
                  0.006)
    for side in ("a", "b"):
        own = sum(r["duration_s"] or 0.0 for r in events
                  if r["category"] == STOP and r["athlete_side"] == side.upper())
        tally.compare(where, f"athlete_{side}_stopped_time_s", bout[f"athlete_{side}_stopped_time_s"],
                      round(own, 2), 0.006)
        tally.compare(where, f"athlete_{side}_active_time_s", bout[f"athlete_{side}_active_time_s"],
                      round(max(0.0, (seconds or 0.0) - own), 2), 0.006)


def check_rounds_and_marks(rules: Rules, bout: dict, rounds: list[dict], marks: list[dict], tally: Tally) -> None:
    fps = bout["fps"] or 30.0
    for r in rounds:
        where = f"{bout['session_key']} round {r['round']} {r['athlete_side'] or 'bout'}"
        a, b = r["start_frame"], r["end_frame"]
        tally.compare(where, "start_s", r["start_s"], None if a is None else round(a / fps, 2), 0.006)
        tally.compare(where, "end_s", r["end_s"], None if b is None else round(b / fps, 2), 0.006)
        tally.compare(where, "duration_s", r["duration_s"],
                      None if a is None or b is None else round((b - a + 1) / fps, 2), 0.006)
    for m in marks:
        tally.compare(f"{bout['session_key']} mark {m['mark_n']}", "state", m["state"],
                      rules.label.get("state_key", {}).get(m["state_key"], m["state_key"]))


def round_lists(rules: Rules, bout: dict, rounds: list[dict]):
    bout_rounds = [r for r in rounds if not r["athlete_side"]]
    own = defaultdict(list)
    for r in rounds:
        if r["athlete_side"]:
            own[r["athlete_side"]].append(r)
    chosen = dict(own) if own else bout_rounds
    first, last = bout["fight_start_frame"], bout["fight_end_frame"]
    if not rules.multi_round and first is not None and last is not None and last > first:
        whole = [{"round": 1, "start_frame": first, "end_frame": last}]

        def complete(rows):
            return any(r["start_frame"] is not None and r["end_frame"] is not None for r in rows)

        if isinstance(chosen, dict):
            chosen = {k: (v if complete(v) else whole) for k, v in chosen.items()}
        else:
            chosen = chosen if complete(chosen) else whole
    return chosen


def round_rows(chosen, side: str) -> list[dict]:
    if isinstance(chosen, dict):
        return chosen.get(side) or chosen.get("") or []
    return chosen


def rounds_of(chosen, side: str) -> dict[int, tuple]:
    rows = round_rows(chosen, side)
    total = max(1, len(rows))
    out = {}
    for r in rows:
        if 1 <= (r["round"] or 0) <= total:
            out[r["round"]] = (r["start_frame"], r["end_frame"])
    return {n: out.get(n, (None, None)) for n in range(1, total + 1)}


def marked_intervals(marks: list[tuple[int, str]], first: int, last: int) -> list[tuple[int, int, str]]:
    state = None
    for frame, key in marks:
        if frame > first:
            break
        state = key
    points = [(first, state)] + [(f, k) for f, k in marks if first < f <= last]
    out = []
    for i, (frame, key) in enumerate(points):
        end = points[i + 1][0] - 1 if i + 1 < len(points) else last
        if key is not None and end >= frame:
            out.append((frame, end, key))
    return out


def derived_intervals(rows: list[dict], first: int, last: int, fps: float, gap_s: float, states: list[str]):
    fps = max(float(fps), 1.0)
    gap = int(round(float(gap_s) * fps))
    actions, bridges, stops, blind = [], [], [], []
    for r in rows:
        a, b = r["start_frame"], r["end_frame"]
        if b < a or b < first or a > last:
            continue
        category = str(r["category"] or "").upper()
        if category == STOP:
            stops.append((a, b))
        elif category == "UNIDENTIFIED" and str(r.get("reason") or "").strip() == VIDEO_FAULT:
            blind.append((a, b))
        elif (r["action"] or "") == BRIDGE:
            bridges.append((a, b))
        elif category in ACTION_CATEGORIES:
            actions.append((a, b))
    attacks = merge(actions, gap)
    for _ in range(len(bridges) + 1):
        changed = False
        for attack in attacks:
            for c, d in bridges:
                if c < attack[0] and attack[0] - d <= gap + 1:
                    attack[0] = c
                    changed = True
        if not changed:
            break
    attacks = merge(attacks, gap)
    stopped = clip(merge(stops), first, last)
    attacks = clip(minus(attacks, stopped), first, last)
    unseen = clip(minus(merge(blind), stopped), first, last)
    attacks = minus(attacks, unseen)
    if "unobservable" not in states:
        unseen = []
    busy = merge(attacks + stopped + unseen)
    out = ([(a, b, "fighting") for a, b in attacks] + [(a, b, "stoppage") for a, b in stopped]
           + [(a, b, "unobservable") for a, b in unseen]
           + [(a, b, "non_fighting") for a, b in free_time(busy, first, last)])
    return sorted(out, key=lambda t: t[0])


def summary(intervals, first: int, last: int, fps: float, states: list[str]) -> dict:
    fps = max(float(fps), 1.0)
    total = max(0, last - first + 1)
    frames = dict.fromkeys(states, 0)
    fighting = []
    for a, b, key in intervals:
        a, b = max(a, first), min(b, last)
        if b < a or key not in frames:
            continue
        frames[key] += b - a + 1
        if key == "fighting":
            fighting.append(b - a + 1)
    seen = total - frames.get("unobservable", 0)
    return {"total": total / fps, "seconds": {k: n / fps for k, n in frames.items()},
            "pct": {k: (100.0 * n / total if total else 0.0) for k, n in frames.items()},
            "observed": {k: (100.0 * n / seen if seen > 0 else 0.0) for k, n in frames.items()
                         if k != "unobservable"},
            "periods": len(fighting), "mean": sum(fighting) / len(fighting) / fps if fighting else 0.0,
            "without": max(0, total - sum(frames.values())) / fps}


def agreement(one, other, first: int, last: int) -> tuple[float, int]:
    def by_frame(intervals):
        state = {}
        for a, b, key in intervals:
            for f in range(max(a, first), min(b, last) + 1):
                state[f] = key
        return state

    x, y = by_frame(one), by_frame(other)
    common = [f for f in x if f in y]
    if not common:
        return 0.0, 0
    return sum(1 for f in common if x[f] == y[f]) / len(common), len(common)


def compare_keyed(tally: Tally, where: str, written: dict, expected: dict, tolerance) -> None:
    for k in sorted(set(written) | set(expected), key=str):
        place = f"{where} {k}"
        if k not in written or k not in expected:
            tally.missing(place, "only in the workbook" if k in written else "not in the workbook")
            continue
        for column, value in expected[k].items():
            tally.compare(place, column, written[k][column], value, tolerance(column))


def check_time_motion(rules: Rules, bout: dict, events: list[dict], rounds: list[dict], marks: list[dict],
                      sheets: dict, tally: Tally) -> None:
    key = bout["session_key"]
    mine = {name: [r for r in sheets[name] if r["session_key"] == key]
            for name in ("tm_rounds", "tm_states", "tm_intervals")}
    if bout["analysis_mode"] == "technical_tactical":
        for name, rows in mine.items():
            for _r in rows:
                tally.missing(f"{key} {name}", "row written for a technical-tactical session")
        return
    fps = bout["fps"] or 30.0
    step = max(float(fps), 1.0)
    states = rules.states
    observable = "unobservable" in states
    by_side = defaultdict(list)
    for m in sorted(marks, key=lambda m: m["mark_n"]):
        if m["state_key"] in KNOWN_STATES:
            by_side[side_key(m)].append((m["start_frame"], m["state_key"]))
    chosen = round_lists(rules, bout, rounds)
    sides = [s for s in ("A", "B") if by_side.get(s) or any(
        r["athlete_side"] == s and r["category"] not in (PHASE, STOP) for r in events)]
    if by_side.get(""):
        sides.append("")
    gap = bout["tm_gap_s"] if bout["tm_gap_s"] is not None else 2.0
    expected_rounds, expected_states, expected_intervals = {}, {}, {}
    for side in sides:
        ordered = sorted(by_side.get(side, []))
        rows = [r for r in events if r["category"] != PHASE
                and (not side or r["athlete_side"] == side or r["category"] == STOP)]
        totals = {}
        for number, (first, last) in rounds_of(chosen, side).items():
            if first is None or last is None:
                continue
            from_marks = marked_intervals(ordered, first, last) if ordered else []
            from_rows = derived_intervals(rows, first, last, fps, gap, states) if rows and bout["tm_derive"] else []
            agree = agreement(from_marks, from_rows, first, last) if from_marks and from_rows else None
            for source, intervals in (("marked", from_marks), ("derived", from_rows)):
                if not intervals:
                    continue
                s = summary(intervals, first, last, fps, states)
                expected_rounds[(side, "round", number, source)] = {
                    "round_s": two(s["total"]), "fighting_periods": s["periods"],
                    "mean_fighting_period_s": two(s["mean"]), "without_phase_s": two(s["without"]),
                    "agreement_pct": None if agree is None else round(100.0 * agree[0], 1),
                    "frames_compared": None if agree is None else agree[1],
                    "marked_intervals_total_s": None, "pause_after_s": None}
                for state in states:
                    expected_states[(side, "round", number, source, state)] = {
                        "state": rules.label.get("state_key", {}).get(state, state),
                        "time_s": two(s["seconds"][state]), "pct_of_round": round(s["pct"][state], 1),
                        "pct_of_observed": round(s["observed"].get(state, 0.0), 1)
                        if observable and state != "unobservable" else None}
                t = totals.setdefault(source, {"total": 0.0, "periods": 0, "attack_s": 0.0, "without": 0.0,
                                               **dict.fromkeys(states, 0.0)})
                t["total"] += s["total"]
                t["periods"] += s["periods"]
                t["attack_s"] += s["mean"] * s["periods"]
                t["without"] += s["without"]
                for state in states:
                    t[state] += s["seconds"][state]
        for source, t in totals.items():
            expected_rounds[(side, "bout", None, source)] = {
                "round_s": two(t["total"]), "fighting_periods": t["periods"],
                "mean_fighting_period_s": two(t["attack_s"] / t["periods"] if t["periods"] else 0.0),
                "without_phase_s": two(t["without"]), "agreement_pct": None, "frames_compared": None,
                "marked_intervals_total_s": None, "pause_after_s": None}
            seen = t["total"] - t.get("unobservable", 0.0)
            for state in states:
                expected_states[(side, "bout", None, source, state)] = {
                    "state": rules.label.get("state_key", {}).get(state, state),
                    "time_s": two(t[state]),
                    "pct_of_round": round(100.0 * t[state] / t["total"] if t["total"] else 0.0, 1),
                    "pct_of_observed": (round(100.0 * t[state] / seen, 1) if seen > 0 else 0.0)
                    if observable and state != "unobservable" else None}
    for side, side_marks in by_side.items():
        if not side_marks or not round_rows(chosen, side):
            continue
        limits = rounds_of(chosen, side)
        for number, (first, last) in limits.items():
            if first is None or last is None:
                continue
            listed = marked_intervals(sorted(side_marks), first, last)
            if not listed:
                continue
            expected_intervals[(side, number)] = [
                {"interval_n": n, "state_key": state, "state": rules.label.get("state_key", {}).get(state, state),
                 "start_frame": a, "end_frame": b, "start_s": round(a / fps, 2), "end_s": round(b / fps, 2),
                 "duration_s": round((b - a + 1) / step, 2)} for n, (a, b, state) in enumerate(listed, 1)]
            row = expected_rounds.get((side, "round", number, "marked"))
            if row is None:
                continue
            row["marked_intervals_total_s"] = round(sum((b - a + 1) / step for a, b, _s in listed), 2)
            following = limits.get(number + 1, (None, None))[0]
            if last is not None and following is not None and following - last > 1:
                row["pause_after_s"] = round((following - last - 1) / step, 2)

    def tolerance(column):
        if column in ("fighting_periods", "frames_compared", "state"):
            return None
        return 0.006

    compare_keyed(tally, f"{key} tm_rounds",
                  {(side_key(r), r["scope"], r["round"], r["source"]): r for r in mine["tm_rounds"]},
                  expected_rounds, tolerance)
    compare_keyed(tally, f"{key} tm_states",
                  {(side_key(r), r["scope"], r["round"], r["source"], r["state_key"]): r for r in mine["tm_states"]},
                  expected_states, tolerance)
    written = defaultdict(list)
    for r in mine["tm_intervals"]:
        written[(side_key(r), r["round"])].append(r)
    for k in sorted(set(written) | set(expected_intervals), key=str):
        where = f"{key} tm_intervals {k}"
        theirs, ours = written.get(k, []), expected_intervals.get(k, [])
        if len(theirs) != len(ours):
            tally.missing(where, f"{len(theirs)} intervals written, {len(ours)} expected")
        for r, e in zip(theirs, ours):
            for column, value in e.items():
                tally.compare(f"{where} {e['interval_n']}", column, r[column], value,
                              0.006 if column.endswith("_s") else None)


def check_technical_tactical(rules: Rules, bout: dict, events: list[dict], sheets: dict, tally: Tally) -> None:
    key = bout["session_key"]
    summary_rows = [r for r in sheets["tt_summary"] if r["session_key"] == key]
    count_rows = [r for r in sheets["tt_counts"] if r["session_key"] == key]
    mode = bout["analysis_mode"]
    if mode == "time_motion":
        for _r in summary_rows + count_rows:
            tally.missing(f"{key} tt", "row written for a time-motion session")
        return
    timed = mode != "technical_tactical"
    dimensions = list(DIMENSIONS.items())
    dimensions.append(("side", next((c for c, s in rules.source.items() if s == "q:Sidedness"), None)))
    if rules.protocol:
        for level in rules.protocol.get("levels", [])[1:]:
            dimensions.append((f"question:{level['id']}",
                               next((c for c, s in rules.source.items() if s == f"q:{level['id']}"), None)))
    expected_summary, expected_counts = {}, Counter()
    outcome = rules.label.get("outcome", {})
    for side in ("A", "B"):
        everything = [r for r in events if r["athlete_side"] == side and r["category"] != PHASE]
        actions = [r for r in everything if r["category"] != STOP]
        stops = [r for r in everything if r["category"] == STOP]
        scored_stops = [r for r in stops if rules.points(r["score"]) > 0] if "sanction_points" in rules.metrics \
            else []
        plain = [r for r in stops if r not in scored_stops] if rules.stops_with_score_apart else stops
        values = {"actions": len(actions),
                  "scored_actions": sum(1 for r in actions if rules.points(r["score"]) > 0),
                  "points": sum(rules.points(r["score"]) for r in actions),
                  "sanction_points": sum(rules.points(r["score"]) for r in scored_stops),
                  "sanctions": sum(1 for r in (everything if rules.sanctions_with_stops else actions)
                                   if rules.sanction(r))}
        if timed:
            lengths = [float(r["duration_s"] or 0.0) for r in actions]
            values["mean_action_duration_s"] = round(sum(lengths) / len(lengths), 2) if lengths else 0.0
            values["total_action_time_s"] = round(sum(lengths), 1)
        for metric in rules.metrics:
            if metric in values:
                expected_summary[(side, metric)] = {"value": values[metric]}
        for r in actions:
            for dimension, column in dimensions:
                if column is None or not r.get(column):
                    continue
                item = str(r[column])
                if dimension == "outcome":
                    item = str(outcome.get(item, item))
                expected_counts[(side, dimension, item)] += 1
            expected_counts[(side, "round", f"Round {r['round']}" if r["round"] else "No round")] += 1
        for r in plain:
            expected_counts[(side, "referee_stop", str(r["action"] or "Stop"))] += 1
    compare_keyed(tally, f"{key} tt_summary", {(r["athlete_side"], r["metric_key"]): r for r in summary_rows},
                  expected_summary, lambda column: 0.006)
    written = {(r["athlete_side"], r["dimension_key"], r["item"]): r for r in count_rows}
    items = {(dimension, item) for _side, dimension, item in set(expected_counts) | set(written)}
    expected = {(side, dimension, item): {"n": expected_counts.get((side, dimension, item), 0)}
                for side in ("A", "B") for dimension, item in items}
    compare_keyed(tally, f"{key} tt_counts", written, expected, lambda column: None)


def recalculate(path: Path) -> dict:
    sheets = sheets_of(path)
    rules = Rules(sheets)
    sections = {name: Tally() for name in ("events", "bouts", "rounds_and_marks", "time_motion",
                                           "technical_tactical")}
    for bout in sheets["bouts"]:
        key = bout["session_key"]
        events = [r for r in sheets["events"] if r["session_key"] == key]
        rounds = [r for r in sheets["rounds"] if r["session_key"] == key]
        marks = [r for r in sheets["phase_marks"] if r["session_key"] == key]
        check_events(rules, bout, events, sections["events"])
        check_bout(rules, bout, events, sections["bouts"])
        check_rounds_and_marks(rules, bout, rounds, marks, sections["rounds_and_marks"])
        check_time_motion(rules, bout, events, rounds, marks, sheets, sections["time_motion"])
        check_technical_tactical(rules, bout, events, sheets, sections["technical_tactical"])
    for problem in rules.problems:
        sections["events"].missing("dictionary", problem)
    return {"workbook": path.name, "sport": rules.about.get("sport"),
            "modes": sorted({b["analysis_mode"] for b in sheets["bouts"]}),
            "sections": {name: t.as_dict() for name, t in sections.items()},
            "checks": sum(t.checks for t in sections.values()),
            "reproduced": sum(t.reproduced for t in sections.values())}


def workbooks(argument: Path) -> list[Path]:
    if argument.is_dir():
        return sorted(p for p in argument.glob("*.xlsx") if not p.name.startswith("~$"))
    return [argument]


def report(results: list[dict], indent: str = "") -> tuple[int, int]:
    for r in results:
        print(f"{indent}{r['workbook']} ({r['sport']}, {', '.join(r['modes'])}): "
              f"{r['reproduced']}/{r['checks']} values reproduced")
        for name, s in r["sections"].items():
            if s["checks"]:
                print(f"{indent}   {name}: {s['reproduced']}/{s['checks']}")
            for d in s["differences"]:
                print(f"{indent}      {d}")
    return sum(r["checks"] for r in results), sum(r["reproduced"] for r in results)


def main():
    data = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "examples" / "illustrative_bout"
    results = [recalculate(path) for path in workbooks(data)]
    total, ok = report(results)
    print(f"total: {ok}/{total} values reproduced")
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps({"records": results, "values": total, "reproduced": ok}, indent=1),
                                     encoding="utf-8")
    sys.exit(0 if total and ok == total else 1)


if __name__ == "__main__":
    main()
