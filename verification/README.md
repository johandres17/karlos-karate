# Verification

Commands run from the folder that holds `src/`, with `QT_QPA_PLATFORM=offscreen`. The results of Karlos 1.0.1 are
in `results/`.

| Check | Command | Result |
|---|---|---|
| Test suite | `cd src && python -m pytest -q` | |
| Frame access | `python verification/check_frame_access.py OUT.json VIDEO [VIDEO ...]` | `frame_access.json` |
| Frame timing | `python verification/check_frame_timing.py OUT.json VIDEO [VIDEO ...]` | `frame_timing.json` |
| Known-frame clips | `python verification/make_known_frame_videos.py clips --with-1080p --with-other-timing` | `known_frame_clips_manifest.json` |
| | `python verification/check_known_frames.py OUT.json CLIP [CLIP ...]` | `known_frames.json`, `known_frames_other_timing.json` |
| | the same command with one variable-rate clip given ten times | `known_frames_positions_*.json` |
| Converted clips | `ffmpeg -i CLIP -vf fps=30000/1001 -c:v libx264 -crf 18 -c:a copy OUT.mp4`, then frame timing and frame access | `conversion_frame_timing.json`, `conversion_frame_access.json` |
| Workbook | `python verification/check_workbook.py examples --json OUT.json` | `workbook.json` |
| Round trip | `python verification/check_round_trip.py DATA_DIR OUT.json` | `round_trip.json`, `real_bout_boxing_round_trip.json`, `real_bout_kickboxing_round_trip.json` |
| Calculations | `python verification/check_calculations.py DATA_DIR OUT.json` | `calculations.json`, `real_bout_boxing_calculations.json`, `real_bout_kickboxing_calculations.json` |
| Known answers | `python verification/check_known_answers.py OUT.json` | `known_answers.json` |
| Scripted records | `python verification/make_scripted_records.py SPORT FOLDER 1` | |
| | `python verification/check_scripted_records.py SPORT FOLDER OUT.json` | `scripted_*.json` |
| Threshold | `python examples/threshold_sensitivity.py examples/illustrative_bout/illustrative_bout_combined.karlos OUT.json` | `threshold_sensitivity.json` |
| Branch coverage | `coverage run --branch --parallel-mode --source=src --omit='*/tests/*'`, from `src/` with `-m pytest` and from the top folder with the known-answer, scripted-record and round-trip checks, then `coverage combine` and `coverage report` | `branch_coverage.json` |

`DATA_DIR` is `examples/illustrative_bout`, `examples/real_bouts/boxing` or `examples/real_bouts/kickboxing`; `SPORT` is `taekwondo`, `boxing`,
`kickboxing` or `custom`, with `FOLDER` its folder in `examples/scripted_bouts`. The known-frame clips are passed in
two commands: the first ten clips of `known_frame_clips_manifest.json` in that order, then the last four. The
request set of a clip depends on its position in the command.

## Known answers

A 5,200-frame video at 25 frames/s; bout from frame 100 to 5100 in both passes; 16 records in the integrated
analysis.

| Record | Competitor | Frames | Entry |
|---|---|---|---|
| B1 | AO | 300-312 | Gyaku tsuki, chudan, scored |
| A1 | AKA | 350-362 | Gyaku tsuki, chudan, scored |
| A2 | AKA | 400-650 | Referee stop |
| B8 | AO | 450-600 | Referee stop inside the stop of AKA |
| A3 | AKA | 700-715 | Kizami mawashi geri, jodan, scored |
| B7 | AO | 830-860 | Dodge |
| B2 | AO | 850-1050 | Referee stop that contains the next stop of AKA |
| A4 | AKA | 900-1000 | Referee stop |
| A5, A6 | AKA | 1924-1930, 1950-1960 | Dodges |
| B3 | AO | 2000-2015 | Kizami mawashi geri, chudan, scored |
| B4, B5, B6 | AO | 3000-3010, 3061-3070, 3122-3130 | Gyaku tsuki, not scored |
| A7, A8 | AKA | 4950-4956, 4975-4980 | Gyaku tsuki, not scored |

- **Overlapping records.** Every record keeps the frames that were keyed: B8 is stored as 450-600, inside A2, and
  B2 contains A4.
- **Effective time** (`events.active_time_s`): frames from 100 to the start frame, minus the frames start_frame to
  end_frame - 1 of the competitor's own stops, over 25. AKA has 250 + 100 stopped frames, AO has 150 + 200. A5:
  (1824 - 350) / 25 = 58.96 s; A6: (1850 - 350) / 25 = 60.00 s; A7: (4850 - 350) / 25 = 180.00 s; A8: 181.00 s;
  B8: (450 - 100) / 25 = 14.00 s; B7: (730 - 150) / 25 = 23.20 s; B3: (1900 - 350) / 25 = 62.00 s; B5:
  (2961 - 350) / 25 = 104.44 s.
- **Period**: Minute_1 below 60 s, Minute_2 from 60 s, Minute_3 from 120 s, Minute_4 at exactly 180 s and
  Atoshibaraku above: A5 Minute_1, A6 Minute_2, B3 Minute_2, A7 Minute_4, A8 Atoshibaraku.
- **Points and lead**: yuko 1 for the punches, waza-ari 2 for the chudan kick and ippon 3 for the jodan kick, added
  before each record in the order of `event_id`. Final points 4 for AKA and 3 for AO; B7 has `points_a` 4,
  `points_b` 1 and `lead` -3.
- **Bout**: `fight_duration_s` (5100 - 100) / 25 = 200.00 s; `stopped_time_s`, the union of all stops counted as
  end_frame - start_frame, 250 + 200 = 450 frames (B8 lies inside A2 and A4 inside B2), 18.00 s; `active_time_s`
  182.00 s.
- **Derived phases** (gap round(2 x 25) = 50 frames, stops of both competitors from start to end inclusive): round
  100-5100, 5,001 frames, `round_s` 200.04 s; stops 251 + 201 = 452 frames, 18.08 s. AO: B4 and B5 have 50 frames
  between them and are joined, B5 and B6 have 51 and are not; the stop removes 850-860 from B7; 5 fighting periods
  of 13, 20, 16, 71 and 9 frames, 5.16 s, mean 1.03 s, non-fighting 176.80 s. AKA: 4 periods of 13, 16, 37 and 31
  frames, 3.88 s, mean 0.97 s, non-fighting 178.08 s.

Numbers are compared with a tolerance of 0.0051; labels, counts and frames must be equal.
