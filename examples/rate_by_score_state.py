from __future__ import annotations

import sys

from openpyxl import load_workbook

STATES = ("A ahead", "B ahead", "level")


def state(a: int, b: int) -> str:
    if a == b:
        return "level"
    return "A ahead" if a > b else "B ahead"


def sheet(wb, name: str) -> list[dict]:
    rows = list(wb[name].iter_rows(values_only=True))
    return [dict(zip(rows[0], row)) for row in rows[1:]]


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: python rate_by_score_state.py WORKBOOK.xlsx [A|B or the label of a competitor]")
    wb = load_workbook(sys.argv[1], read_only=True)
    bout = sheet(wb, "bouts")[0]
    events = sheet(wb, "events")
    wb.close()
    labels = {"A": bout["athlete_a_label"], "B": bout["athlete_b_label"]}
    chosen = sys.argv[2] if len(sys.argv) > 2 else "A"
    clock = next((side for side, label in labels.items() if chosen in (side, label)), None)
    if clock is None:
        sys.exit(f"{chosen} is neither A, B, {labels['A']} nor {labels['B']}")
    fps = float(bout["fps"])
    start, end = int(bout["fight_start_frame"]), int(bout["fight_end_frame"])
    stoppages = sorted((row["start_frame"], row["end_frame"]) for row in events
                       if row["category"] == "REFEREE STOP" and row["athlete_side"] == clock)

    def effective(frame: int) -> float:
        stopped = sum(max(0, min(last, frame) - max(first, start)) for first, last in stoppages)
        return ((frame - start) - stopped) / fps

    actions = sorted((row for row in events if row["category"] != "REFEREE STOP"),
                     key=lambda row: (row["start_frame"], row["end_frame"]))
    changes = [(row["start_frame"], row["athlete_side"], row["points"]) for row in actions if row["points"]]
    limits = [start] + [change[0] for change in changes] + [end]
    score = {"A": 0, "B": 0}
    seconds = dict.fromkeys(STATES, 0.0)
    for k in range(len(limits) - 1):
        if k > 0:
            score[changes[k - 1][1]] += changes[k - 1][2]
        seconds[state(score["A"], score["B"])] += effective(limits[k + 1]) - effective(limits[k])
    attacks = {name: {"A": 0, "B": 0} for name in STATES}
    for row in actions:
        if row["category"] == "ATTACK":
            attacks[state(row["points_a"], row["points_b"])][row["athlete_side"]] += 1
    print(f"clock: stoppages of {labels[clock]}; effective time: {effective(end):.2f} s")
    for name in STATES:
        if seconds[name] <= 0:
            continue
        shown = name.replace("A ", f"{labels['A']} ").replace("B ", f"{labels['B']} ")
        counts = {labels[side]: count for side, count in attacks[name].items()}
        per_minute = {labels[side]: round(count / seconds[name] * 60, 1) for side, count in attacks[name].items()}
        print(f"{shown}: {seconds[name]:.1f} s; attacks {counts}; per minute {per_minute}")


if __name__ == "__main__":
    main()
