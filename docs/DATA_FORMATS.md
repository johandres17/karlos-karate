# Data formats

## Session file (`.karlos`)

A session is a JSON document stored in a `.karlos_sessions` folder next to the video. There is one file for each
combination of video, observer, occasion and mode:

    <video name>__<observer>__<occasion>.karlos        combined mode
    <video name>__<observer>__<occasion>__tm.karlos    time-motion mode
    <video name>__<observer>__<occasion>__tt.karlos    technical-tactical mode

Main keys:

| Key | Content |
|---|---|
| `esquema`, `programa` | Version of the session format and of the program that wrote the file. |
| `video_path` | Name of the video file. |
| `bout_info` | Details of the bout (competition, category, weight, athletes, observer) and the mode in `analysis`: `time_motion`, `technical_tactical` or `complete` (the combined mode, also the default when the key is absent). |
| `fight_start`, `fight_end` | First and last frame of the bout. |
| `annotations` | The list of annotations (see below). |
| `fases` | Time-motion marks, in the time-motion mode. |
| `evaluator_id`, `occasion` | Observer and occasion of the pass. |
| `last_saved`, `save_counter` | Time and count of the last save. |

Each annotation holds, among others: `athlete` (AKA or AO), `category`, `subcategory`, `technique`, `level`,
`score`, `f_start`, `f_end`, `duration_s`, `timestamp` (time at which the row was created), `notes` and
`sport_specific_data`, whose keys are `stance` (lead or rear limb), `action_type` (tactical context), `contact`
(outcome), `sanction` (penalty linked to an attack) and `reason` (of an unidentifiable action).

The file also keeps values written while annotating, such as `aka_fouls`, `ao_fouls` and the `active_play_s` of
each row. The program does not read them back for its calculations: scores, penalty counts and effective bout
time are recalculated from the annotations for every view and export, and the exported values are the ones to
use.

## CSV

Every mode exports the same 23 columns, one row per annotation. Lines that begin with `#` form a header with the
mode, the program version, the video name, the frame rate, the first and last frame of the bout and the details
of the bout. Columns that do not apply to a mode or to a category stay empty.

| Column | Content |
|---|---|
| `n` | Row number. |
| `t_s` | Time of the onset frame in the video (s). |
| `active_s` | Effective bout time at onset (s): time since the start of the bout minus the stoppages of the same pass. Empty in the technical-tactical mode, which records no stoppages. |
| `phase` | Minute of effective bout time (`Minute_1` to `Minute_3`; `Atoshibaraku` beyond 180 s). It is not the official warning of the last 15 s. |
| `f_start`, `f_end` | First and last frame of the annotation. They are equal for an event. |
| `athlete` | AKA (red belt) or AO (blue belt). |
| `category` | `ATTACK`, `DEFENSE`, `TACTICS`, `PENALTY`, `UNIDENTIFIED`, `REFEREE STOP` or, in the time-motion mode, `PHASE`. |
| `group` | Technique family for attacks and defences; reason for a penalty. |
| `action` | Technique, tactical action, penalty grade or, for `PHASE`, the state (`fighting`, `non_fighting`, `stoppage`, `unobservable`). |
| `level` | Target level of an attack (Jodan or Chudan), limb of a feint, or reason of an unidentifiable action. |
| `stance` | Lead or rear limb. |
| `context` | Tactical context of an attack: Direct, Counter, Anticipation or Combination. |
| `outcome` | Outcome of an attack. |
| `sanction` | Penalty linked to an attack. |
| `reason` | Reason of an unidentifiable action. |
| `score` | Points awarded: `YUKO` (1), `WAZA` (2) or `IPPON` (3); `NONE` otherwise. |
| `pts_aka`, `pts_ao` | Score of each athlete before the action. |
| `lead` | Score difference before the action, from the point of view of the athlete of the row. |
| `pen_aka`, `pen_ao` | Penalty count of each athlete before the action. |
| `notes` | Free text. |

The state `non_fighting` is the preparatory activity of the article and of the reports.

## XLSX workbook

| Sheet | Modes | Content |
|---|---|---|
| `Bout Info` | All | Details of the bout, mode and program version. In the combined mode, also the totals of effective and stopped time. |
| `Annotations` | All | One row per annotation, with the build that wrote the file. `Sequence_ID` numbers the runs of annotations of one athlete that start within 1.5 s of each other; it is a convenience for sorting and is not used in any calculation. |
| `Technical-Tactical` | Technical-tactical, combined | Counts by athlete, category, technique, limb, tactical context and outcome; points and penalties. |
| `Time-Motion` | Time-motion, combined | Duration and proportion of each state, number and mean duration of fighting periods, and the individual intervals. In the combined mode the states are derived from the actions. |
| `Time-Motion matrix` | Time-motion, combined | The intervals of the two athletes side by side. |

In the `Time-Motion` sheet, the summary uses the inclusive convention (last − first + 1 frames) and the duration
listed for each interval uses the difference between its start and end times. `Fight Duration (s)` in
`Bout Info` is also a difference between the end and start frames, so it is one frame shorter than `Round s` in
the `Time-Motion` sheet (370.17 s and 370.20 s in the example).
