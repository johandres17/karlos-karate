_ACCION = ["Attack", "Counter", "Anticipation", "Combination"]
_LADO = ["Lead", "Rear"]
_ARRIBA = ["Head", "Torso"]
_TODAS = ["Head", "Torso", "Legs"]


def _ataque(nombre, abbr, tecla, lado=None, zonas=None, extra=None):
    dims = {}
    if lado:
        dims["Stance"] = list(lado)
    if zonas:
        dims["Target"] = list(zonas)
    dims.update(extra or {})
    dims["Action"] = list(_ACCION)
    return {"name": nombre, "abbr": abbr, "has_level": True, "shortcut": tecla,
            "levels_config": dims}


def _simple(nombre, abbr, tecla=""):
    return {"name": nombre, "abbr": abbr, "has_level": False, "shortcut": tecla}


SPORT_CONFIG = {
    "time_motion": {
        "gap_s": 2.0,
        "phases": ["fighting", "non_fighting", "stoppage"],
        "letters": ["C", "V", "H"],
        "default_analysis": "complete",
        "remove_key": "Shift+C",
        "phase_labels": {"fighting": "high-intensity activity",
                         "non_fighting": "low-intensity activity",
                         "stoppage": "referee pause"},
        "method_note": (
            "The phases are those of the time-motion study of elite kickboxing by Ouergui et al. "
            "(2014), J Strength Cond Res 28(12):3537-3543, doi:10.1519/JSC.0000000000000579 "
            "(WAKO World Championships 2009 and 2011, 3 x 2 min). high-intensity activity: "
            "offensive or defensive actions, from the moment a foot or a hand moves to start the "
            "attack until the foot or hand of the last strike is back on the floor or in guard, "
            "the striking or blocking limb is retracted, a knock down follows or the referee "
            "signals to stop. low-intensity activity: preparation and observation, stable "
            "positions or low-effort movements without opposition. referee pause: from the "
            "referee's break signal, or from a competitor falling, until the signal to resume. "
            "Marked: keyed in with 1, 2 and 3 (or C, V and H). Derived: from the annotated "
            "actions and the referee stops."),
        "analyses": [("Technical-tactical", "technical_tactical"),
                     ("Time-motion", "time_motion"),
                     ("Integrated", "complete")],
    },
    "app": {
        "min_width": 1440,
        "min_height": 860,
        "font_family": "",
        "font_size": 11,
    },
    "sport": {
        "id": "kickboxing",
        "name": "Kickboxing",
        "short": "KB",
        "athlete_a_label": "Red",
        "athlete_b_label": "Blue",
    },
    "colors": {
        "background": "#0B0D10",
        "panel": "#14171C",
        "border": "#22262E",
        "text": "#E1E7EF",
        "muted": "#798394",
        "aka": "#E5534B",
        "ao": "#4384E6",
        "punch": "#208B7A",
        "kick": "#3866C2",
        "sweep": "#854C9E",
        "state": "#637083",
        "accent": "#E8B33A",
        "green": "#2B9E66",
        "yellow": "#D5A021",
    },
    "levels": list(_TODAS),
    "scoring": {
        "SCORED": {"points": 1, "label": "Scored          [1]", "color": "#2B9E66", "shortcut": "1"},
        "BLOCKED": {"points": 0, "label": "Blocked         [2]", "color": "#D5A021", "shortcut": "2"},
        "MISSED": {"points": 0, "label": "Missed          [3]", "color": "#798394", "shortcut": "3"},
        "FOUL": {"points": 0, "label": "Foul            [4]", "color": "#E5534B", "shortcut": "4"},
    },
    "taxonomy": [
        {
            "name": "PUNCHES",
            "category": "ATTACK",
            "color": "#208B7A",
            "range": "close",
            "scoring_rules": {},
            "techniques": [
                _ataque("Jab", "JAB", "1", ["Lead"], _ARRIBA),
                _ataque("Cross", "CRS", "2", ["Rear"], _ARRIBA),
                _ataque("Hook", "HOK", "3", _LADO, _ARRIBA),
                _ataque("Uppercut", "UPC", "4", _LADO, _ARRIBA),
                _ataque("Spinning Back Fist", "SBF", "5", None, _ARRIBA),
            ],
        },
        {
            "name": "KICKS",
            "category": "ATTACK",
            "color": "#3866C2",
            "range": "long",
            "scoring_rules": {},
            "techniques": [
                _ataque("Roundhouse Kick", "RHK", "Q", _LADO, _ARRIBA),
                _ataque("Low Kick", "LOK", "", _LADO, ["Legs"],
                        {"Leg Zone": ["Outside Thigh", "Inside Thigh", "Calf"]}),
                _ataque("Front Kick", "FRK", "W", _LADO, _ARRIBA),
                _ataque("Side Kick", "SDK", "E", _LADO, _ARRIBA),
                _ataque("Heel Kick", "HLK", "T", _LADO, _TODAS),
                _ataque("Spinning Back Kick", "SBK", "Y", None, _ARRIBA),
                _ataque("Spinning Heel Kick", "SHK", "U", None, _TODAS),
                _ataque("Crescent Kick", "CRK", "", _LADO, _ARRIBA),
                _ataque("Axe Kick", "AXK", "", _LADO, _ARRIBA),
                _ataque("Jump Kick", "JPK", "", None, _TODAS),
            ],
        },
        {
            "name": "KNEES",
            "category": "ATTACK",
            "color": "#3866C2",
            "range": "close",
            "scoring_rules": {},
            "techniques": [
                _ataque("Front Knee", "FKN", "Z", _LADO, _TODAS),
                _ataque("Circular Knee", "CKN", "X", _LADO, _TODAS),
                _ataque("Clinch Knee", "KNC", "", None, _TODAS),
            ],
        },
        {
            "name": "SWEEPS",
            "category": "ATTACK",
            "color": "#854C9E",
            "range": "close",
            "scoring_rules": {},
            "techniques": [
                _ataque("Foot Sweep", "FSW", "M"),
            ],
        },
        {
            "name": "DEFENSE",
            "category": "DEFENSE",
            "color": "#637083",
            "range": "mid",
            "scoring_rules": {},
            "techniques": [
                _simple("Block", "BLK", "6"),
                _simple("Check", "CHK", "7"),
                _simple("Parry", "PRY", "8"),
                _simple("Slip", "SLP", "9"),
                _simple("Duck", "DCK"),
                _simple("Lean Back", "LNB"),
                _simple("Roll", "ROL"),
                _simple("Step Back", "STB", "0"),
                _simple("Leg Catch", "LGC"),
            ],
        },
        {
            "name": "TACTICS",
            "category": "TACTICS",
            "color": "#F58732",
            "range": "",
            "scoring_rules": {},
            "techniques": [
                {"name": "Feint", "abbr": "FNT", "has_level": True, "shortcut": "=",
                 "levels_config": {"Limb": ["Hand", "Foot", "Body"]}},
                _simple("Clinch", "CLN", "-"),
            ],
        },
        {
            "name": "FOULS",
            "category": "FOUL",
            "color": "#E5534B",
            "range": "",
            "scoring_rules": {},
            "techniques": [
                _simple("Holding", "HLD", "["),
                _simple("Grabbing the Leg", "GRL", "]"),
                _simple("Head Butt", "HDB"),
                _simple("Elbow Attack", "ELB"),
                _simple("Groin Attack", "GRA"),
                _simple("Attack to the Back of Head", "BOH"),
                _simple("Attack After Break", "AAB"),
                _simple("Pushing", "PSH"),
                _simple("Wrestling", "WRS"),
                _simple("Turning Away", "TNA"),
                _simple("Avoiding Fight", "AVF"),
                _simple("Clinching", "CLG"),
                _simple("Ducking Below the Waist", "DBW"),
                _simple("Falling Down", "FLD"),
                _simple("Illegal Leg Attack", "ILA"),
                _simple("Attack to Illegal Target", "AIT"),
                _simple("Open Hand Attack", "OHA"),
                _simple("Forearm Attack", "FRA"),
                _simple("Shoulder Attack", "SHA"),
                _simple("Attack on Downed Opponent", "ADO"),
                _simple("Throwing", "THR"),
                _simple("Holding the Ropes", "HRP"),
                _simple("Spitting the Mouth Guard", "SMG"),
                _simple("Unsportsmanlike Conduct", "USC"),
                _simple("Leaving the Ring", "LVR"),
            ],
        },
        {
            "name": "UNIDENTIFIED",
            "category": "UNIDENTIFIED",
            "color": "#8A8F98",
            "range": "",
            "scoring_rules": {},
            "techniques": [
                _simple("Unidentifiable", "N/I"),
            ],
        },
        {
            "name": "REFEREE",
            "category": "REFEREE STOP",
            "color": "#D5A021",
            "range": "",
            "scoring_rules": {},
            "techniques": [
                _simple("Referee Stop", "STP", "Ctrl+R"),
            ],
        },
    ],
    "referee_stop_types": [
        {"name": "Break", "abbr": "BRK", "shortcut": "B", "color": "#D5A021"},
        {"name": "Knock Down", "abbr": "KD", "shortcut": "K", "color": "#F58732"},
        {"name": "Verbal Warning", "abbr": "VWR", "shortcut": "V", "color": "#D5A021"},
        {"name": "Official Warning", "abbr": "OWR", "shortcut": "W", "color": "#E5534B"},
        {"name": "Minus Point", "abbr": "MNP", "shortcut": "M", "color": "#E5534B"},
        {"name": "Stop Time", "abbr": "STT", "shortcut": "T", "color": "#637083"},
        {"name": "Medical Time", "abbr": "MED", "shortcut": "E", "color": "#2B9E66"},
        {"name": "Caution", "abbr": "CAU", "shortcut": "C", "color": "#D5A021"},
        {"name": "Disqualification", "abbr": "DISQ", "shortcut": "D", "color": "#E5534B"},
    ],
    "rules": {
        "discipline": "K1 Style",
        "rounds": 3,
        "round_s": 120,
        "rest_s": 60,
        "sanctions": ["OFFICIAL WARNING", "MINUS POINT 1", "MINUS POINT 2", "DISQUALIFICATION"],
        "sanction_marks": ["referee stop - official warning", "referee stop - minus point"],
    },
    "bout_info": {
        "area": "ring",
        "decisions": [
            ["P", "Victory by points"],
            ["KO", "Victory by knock out"],
            ["TKO", "Victory by technical knockout (3rd knock down)"],
            ["RSC", "Victory by stoppage"],
            ["RSC-H", "Victory by stoppage, head blows"],
            ["AB", "Victory by abandonment"],
            ["DISQ", "Victory by disqualification"],
            ["WO", "Victory by walk over"],
        ],
        "guards": ["Orthodox", "Southpaw", "Switch"],
        "age_categories": ["Younger Juniors (15-16)", "Older Juniors (17-18)", "Seniors (19-40)"],
        "competition_types": ["World Championships", "Continental Championships", "World Cup",
                              "Continental Cup", "Regional Championships",
                              "National Championships", "Open Tournament", "Professional"],
        "rounds": ["3", "5"],
        "round_duration": {"3": ["2 min", "3 min"], "5": ["3 min"]},
        "disciplines": ["K1 Style", "Low Kick", "Full Contact"],
        "phases": ["Eliminations", "Round of 32", "Round of 16", "Quarter-Final",
                   "Semi-Final", "Final"],
        "weights": {
            "Male": ["-51 kg", "-54 kg", "-57 kg", "-60 kg", "-63.5 kg", "-67 kg",
                     "-71 kg", "-75 kg", "-81 kg", "-86 kg", "-91 kg", "+91 kg"],
            "Female": ["-48 kg", "-52 kg", "-56 kg", "-60 kg", "-65 kg", "-70 kg", "+70 kg"],
        },
    },
    "video": {
        "speed_options": [1.50, 1.25, 1.0, 0.5, 0.25, 0.125],
        "speed_labels": ["1.50x", "1.25x", "1x", "0.5x", "0.25x", "0.125x"],
        "default_speed_index": 2,
        "wheel_step_small": 1,
        "wheel_step_medium": 2,
        "wheel_step_large": 5,
        "wheel_threshold_small": 120,
        "wheel_threshold_medium": 240,
        "wheel_threshold_large": 480,
    },
}
