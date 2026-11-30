# Verification

Three checks of the operations on which the records depend. They concern how the program processes records, not
the decisions of the observer.

Run them from the root of the repository, with the dependencies of `requirements.txt` installed.

## Frame access

    python verification/check_frame_access.py results.json VIDEO [VIDEO ...]

For each video the script drives the frame-access component of the program through 2,625 requests (seeking,
forward and backward stepping, playback and long sweeps, with a fixed seed) and compares the image returned for
each request with the one obtained by decoding the same file sequentially. It also records response times. Any
video file can be used, including the one written by `examples/make_sample_video.py`.

## Export round trip

    python verification/check_round_trip.py

For the three records in `examples/illustrative_bout`, the script writes the CSV, reads it back with the program
and compares 14 annotated fields of every row, empty values included. Before the comparison, line breaks in the
notes become spaces and a `level` stored as a composite string (three sweeps of the example) is reduced to its
level part, as the export does. The script also confirms that the CSV written now is the same as the CSV stored
in the repository.

## Calculations

    python verification/check_calculations.py

The script recalculates the derived values with code written separately from the program and compares them with
the stored exports: eight CSV columns of the combined record (`t_s`, `active_s`, `phase`, `pts_aka`, `pts_ao`,
`lead`, `pen_aka` and `pen_ao`), the values of the `Time-Motion` sheet and the counts of the `Technical-Tactical`
sheet. Numeric values are compared with a tolerance of 0.006; counts, labels and frame numbers must be equal.

Each script prints one line per record and a total, and ends with a non-zero status if any comparison fails.
`check_round_trip.py` and `check_calculations.py` accept two optional arguments, the folder of the records and
the JSON file in which to write the result:

    python verification/check_calculations.py examples/illustrative_bout calculations.json

Expected totals for the example: 5068/5068 fields preserved and 1306/1306 values reproduced.

## Results for version 1.2

`results/` holds the output of the three checks for version 1.2: `frame_access.json` (20 recordings of
international bouts, identified as Video_01 to Video_20), `round_trip.json` and `calculations.json`.
