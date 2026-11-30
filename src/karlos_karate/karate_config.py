COMBINATORIAL_MAP: dict[str, dict[str, str]] = {
    "Tsuki": {
        "Lead": "Kizami Tsuki",
        "Rear": "Gyaku Tsuki",
    },
    "Mawashi Geri": {
        "Lead": "Kizami Mawashi",
        "Rear": "Mawashi Geri",
    },
    "Ura Mawashi": {
        "Lead": "Kizami Ura Mawashi",
        "Rear": "Ura Mawashi",
    },
    "Mae Geri": {
        "Lead": "Kizami Mae Geri",
        "Rear": "Mae Geri",
    },
    "Yoko Geri": {
        "Lead": "Kizami Yoko Geri",
        "Rear": "Yoko Geri",
    },
    "Ushiro Geri": {
        "Rear": "Ushiro Geri",
    },
}

SPORT_CONFIG = {
    "app": {
        "name": "Karlos Karate",
        "version": "1.2.0",
        "min_width": 1440,
        "min_height": 860,
        "font_family": "Inter,-apple-system,sans-serif",
        "font_size": 11,
    },
    "sport": {
        "id": "karate",
        "name": "Karate",
        "short": "K",
        "athlete_a_label": "AKA",
        "athlete_b_label": "AO",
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
    "levels": ["Jodan", "Chudan"],
    "scoring": {
        "IPPON": {
            "points": 3,
            "label": "IPPON  (3 pts)    [1]",
            "color": "#F58732",
            "shortcut": "1",
        },
        "WAZA": {
            "points": 2,
            "label": "WAZA-ARI (2 pts)  [2]",
            "color": "#D5A021",
            "shortcut": "2",
        },
        "YUKO": {
            "points": 1,
            "label": "YUKO  (1 pt)      [3]",
            "color": "#2B9E66",
            "shortcut": "3",
        },
        "NONE": {
            "points": 0,
            "label": "No Score          [4]",
            "color": "#798394",
            "shortcut": "4",
        },
        "FOUL": {
            "points": 0,
            "label": "FOUL  (Chui)      [5]",
            "color": "#E5534B",
            "shortcut": "5",
        },
    },
    "combinatorial_map": COMBINATORIAL_MAP,
    "taxonomy": [
        {
            "name": "HAND TECHNIQUES",
            "category": "ATTACK",
            "color": "#208B7A",
            "range": "close",
            "scoring_rules": {
                "Jodan": "YUKO",
                "Chudan": "YUKO",
            },
            "techniques": [
                {
                    "name": "Tsuki", "abbr": "TSK", "has_level": True, "shortcut": "1",
                    "levels_config": {
                        "Stance": ["Lead", "Rear"],
                        "Level": ["Jodan", "Chudan"],
                        "Action": ["Direct", "Counter", "Anticipation", "Combination"],
                    },
                },
                {
                    "name": "Uraken", "abbr": "URK", "has_level": True, "shortcut": "2",
                    "levels_config": {
                        "Stance": ["Lead", "Rear"],
                        "Level": ["Jodan", "Chudan"],
                        "Action": ["Direct", "Counter", "Anticipation", "Combination"],
                    },
                },
                {
                    "name": "Other Punch", "abbr": "OTH", "has_level": True, "shortcut": "Q",
                    "levels_config": {
                        "Stance": ["Lead", "Rear"],
                        "Level": ["Jodan", "Chudan"],
                        "Action": ["Direct", "Counter", "Anticipation", "Combination"],
                    },
                },
            ],
        },
        {
            "name": "FOOT TECHNIQUES",
            "category": "ATTACK",
            "color": "#3866C2",
            "range": "mid",
            "scoring_rules": {
                "Jodan": "IPPON",
                "Chudan": "WAZA",
            },
            "techniques": [
                {
                    "name": "Mawashi Geri", "abbr": "MAW", "has_level": True, "shortcut": "3",
                    "levels_config": {
                        "Stance": ["Lead", "Rear"],
                        "Level": ["Jodan", "Chudan"],
                        "Action": ["Direct", "Counter", "Anticipation", "Combination"],
                    },
                },
                {
                    "name": "Ura Mawashi", "abbr": "URA", "has_level": True, "shortcut": "4",
                    "levels_config": {
                        "Stance": ["Lead", "Rear"],
                        "Level": ["Jodan", "Chudan"],
                        "Action": ["Direct", "Counter", "Anticipation", "Combination"],
                    },
                },
                {
                    "name": "Mae Geri", "abbr": "MAE", "has_level": True, "shortcut": "5",
                    "levels_config": {
                        "Stance": ["Lead", "Rear"],
                        "Level": ["Jodan", "Chudan"],
                        "Action": ["Direct", "Counter", "Anticipation", "Combination"],
                    },
                },
                {
                    "name": "Yoko Geri", "abbr": "YOK", "has_level": True, "shortcut": "6",
                    "levels_config": {
                        "Stance": ["Lead", "Rear"],
                        "Level": ["Jodan", "Chudan"],
                        "Action": ["Direct", "Counter", "Anticipation", "Combination"],
                    },
                },
                {
                    "name": "Ushiro Geri", "abbr": "USH", "has_level": True, "shortcut": "7",
                    "levels_config": {
                        "Stance": ["Rear"],
                        "Level": ["Jodan", "Chudan"],
                        "Action": ["Direct", "Counter", "Anticipation", "Combination"],
                    },
                },
                {
                    "name": "Other Kick", "abbr": "OTK", "has_level": True, "shortcut": "W",

                    "levels_config": {
                        "Stance": ["Lead", "Rear"],
                        "Level": ["Jodan", "Chudan"],
                        "Action": ["Direct", "Counter", "Anticipation", "Combination"],
                    },
                },
            ],
        },
        {
            "name": "SWEEPS & TAKEDOWNS",
            "category": "ATTACK",
            "color": "#854C9E",
            "range": "close",
            "scoring_rules": {},
            "techniques": [
                {
                    "name": "Ashi-barai", "abbr": "ASH", "has_level": True, "shortcut": "8",
                    "levels_config": {
                        "Action": ["Direct", "Counter", "Anticipation", "Combination"],
                        "Follow-up": ["None", "Kizami Tsuki", "Gyaku-zuki", "Mawashi Geri", "Other"],
                    },
                },
                {"name": "Takedown", "abbr": "TKD", "has_level": False, "shortcut": "9"},
            ],
        },

        {
            "name": "BLOCKS & EVASIONS",
            "category": "DEFENSE",
            "color": "#637083",
            "range": "close",
            "scoring_rules": {},
            "techniques": [
                {"name": "Hand Block", "abbr": "BLK", "has_level": False, "shortcut": "0"},
                {"name": "Dodge", "abbr": "DGE", "has_level": False, "shortcut": "Z"},
            ],
        },
        {
            "name": "TACTICS",
            "category": "TACTICS",
            "color": "#637083",
            "range": "",
            "scoring_rules": {},
            "techniques": [
                {"name": "Feint", "abbr": "FNT", "has_level": True, "shortcut": "-",
                 "levels_config": {"Limb": ["Upper Limb", "Lower Limb"]}},
                {"name": "Clinch", "abbr": "CLN", "has_level": False, "shortcut": "="},
            ],
        },
        {
            "name": "UNIDENTIFIED",
            "category": "UNIDENTIFIED",
            "color": "#8A8F98",
            "range": "",
            "scoring_rules": {},
            "techniques": [
                {"name": "Unidentifiable", "abbr": "N/I", "has_level": False,
                 "shortcut": ""},
            ],
        },
        {
            "name": "MATCH STATES",
            "category": "REFEREE STOP",
            "color": "#D5A021",
            "range": "",
            "scoring_rules": {},
            "techniques": [
                {"name": "Referee Stop", "abbr": "YME", "has_level": False, "shortcut": "Ctrl+R"},
            ],
        },
    ],
    "referee_stop_types": [
        {"name": "Referee", "abbr": "YME-R", "shortcut": "R", "color": "#E5534B"},
        {"name": "VR", "abbr": "YME-V", "shortcut": "V", "color": "#4384E6"},
        {"name": "Injury", "abbr": "YME-I", "shortcut": "I", "color": "#D5A021"},
    ],
    "bout_info": {
        "category_types": ["Kumite Male", "Kumite Female", "Kata Male", "Kata Female"],
        "weights": {
            "Kumite Male": ["-60 kg", "-67 kg", "-75 kg", "-84 kg", "+84 kg"],
            "Kumite Female": ["-50 kg", "-55 kg", "-61 kg", "-68 kg", "+68 kg"],
            "Kata Male": ["N/A (Kata)"],
            "Kata Female": ["N/A (Kata)"],
        },
        "rounds": ["1"],
        "round_duration": ["3 min"],
        "areas": 8,
    },
    "time_motion": {
        "gap_s": 2.0,
        "phases": ["fighting", "non_fighting", "stoppage", "unobservable"],
        "letters": [],
        "default_analysis": "complete",
        "phases_per_athlete": True,
        "method_note": (
            "The phases are marked once per athlete, as the karate literature "
            "reports time-motion per karateka (Chaabène et al. 2014, Int J Sports "
            "Physiol Perform 9(2):302-308, winners vs defeated; Tabben et al. 2015, "
            "J Sports Sci 33(8):841-849, 60 athletes). Definitions after Chaabène et "
            "al. 2014. fighting: from leaving the "
            "fighting stance towards an exchange until the striking limb is retracted, "
            "the kicking foot is back on the floor and contact has ceased. preparatory: "
            "from HAJIME, or the end of an exchange, until the next exchange or YAME. "
            "stoppage: from YAME to HAJIME. unobservable: the video does not allow "
            "deciding (our addition; excluded when comparing with the literature). "
            "Marked: keyed in with 1, 2, 3 and 4. Derived: from the annotated actions "
            "and the referee stops."),
        "remove_key": "Shift+1",
        "phase_labels": {"non_fighting": "preparatory"},
        "analyses": [("Technical-tactical", "technical_tactical"),
                     ("Time-motion", "time_motion"),
                     ("Complete (both)", "complete")],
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
