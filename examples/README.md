# Examples

## Sample video

`make_sample_video.py` writes a 30 s video (900 frames at 29.97 frames/s) in which every frame shows its own
number and time. It needs only OpenCV and NumPy and makes it possible to try the program, and to check frame
access, without any recording. From the root of the repository:

    python examples/make_sample_video.py sample_bout.mp4

A second argument sets the number of frames.

## Illustrative bout

`illustrative_bout/` holds the three records of the bout used in the article, a women's −50 kg bout from a public
broadcast. The athletes are identified by belt colour (AKA, red; AO, blue) and the records carry no names. The
video belongs to its rights holder and is not redistributed.

| Record | Session | CSV | Workbook | Rows |
|---|---|---|---|---|
| Combined annotation | `illustrative_bout_combined.karlos` | `.csv` | `.xlsx` | 143 |
| Direct time-motion annotation | `illustrative_bout_time_motion.karlos` | `.csv` | `.xlsx` | 94 |
| Technical-tactical record derived from the combined one | `illustrative_bout_technical_tactical.karlos` | `.csv` | `.xlsx` | 125 |

The records were made by the developer of the software. The combined and technical-tactical records describe
one observation: the technical-tactical record keeps every row of the combined record except the stoppages as
an event at its onset frame. The direct time-motion record was annotated by the same observer in a separate
session. The CSV and
XLSX files were exported with Karlos Karate 1.2 from the session files; the formats are described in
[docs/DATA_FORMATS.md](../docs/DATA_FORMATS.md).

The tactical context of the attacks was entered by the observer and is not checked by the program. In this
record the 54 attacks are entered as direct (44) or anticipation (10); combination and counterattack are not
used, so the record shows the format of the `context` column and not the application of the priority order
described in the article.

### Opening the records in the program

The program looks for its session files in a `.karlos_sessions` folder next to the video, under the name of the
video. To open the records without the broadcast, write a placeholder video with enough frames and copy the
session files beside it:

    python examples/make_sample_video.py demo/illustrative_bout.mp4 11200
    mkdir demo/.karlos_sessions
    cp examples/illustrative_bout/illustrative_bout_combined.karlos demo/.karlos_sessions/illustrative_bout__default__1.karlos
    cp examples/illustrative_bout/illustrative_bout_time_motion.karlos demo/.karlos_sessions/illustrative_bout__default__1__tm.karlos
    cp examples/illustrative_bout/illustrative_bout_technical_tactical.karlos demo/.karlos_sessions/illustrative_bout__default__1__tt.karlos

Then start the program, choose a mode and open the folder `demo`. The bout appears in the list with its
annotations (143 rows in the combined mode, 94 in time-motion and 125 in technical-tactical). The placeholder
shows only frame numbers, so the record, the timeline, the reports and the exports can be examined, but not the
actions themselves.
