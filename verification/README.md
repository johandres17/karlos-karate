# Verification

    python verification/check_frame_access.py results.json VIDEO [VIDEO ...]
    python verification/check_frame_timing.py results.json VIDEO [VIDEO ...]
    python verification/make_known_frame_videos.py clips --with-1080p
    python verification/make_known_frame_videos.py clips --with-other-timing
    python verification/check_known_frames.py results.json clips/*.mp4
    python scripts/make_workbook_schema.py
    python verification/check_workbook.py WORKBOOK.xlsx|FOLDER [...] [--json RESULT.json]
    python verification/check_round_trip.py [DATA_DIR] [RESULT.json]
    python verification/check_calculations.py [DATA_DIR|WORKBOOK.xlsx] [RESULT.json]
    python verification/check_known_answers.py [RESULT.json]
    python verification/make_scripted_records.py SPORT FOLDER [SEED] [--protocol PROTOCOL.json] [--video VIDEO]
    python verification/check_scripted_records.py SPORT FOLDER [RESULT.json] [--protocol PROTOCOL.json]

SPORT: taekwondo, boxing, kickboxing or custom.

Conversion of a file with variable frame rate:

    ffmpeg -i input.mp4 -vf fps=30000/1001 -c:v libx264 -crf 18 -c:a copy output.mp4

Branch coverage:

    coverage run --branch --parallel-mode --source=src --omit='*/tests/*' -m pytest src
    coverage run --branch --parallel-mode --source=src --omit='*/tests/*' verification/check_known_answers.py RESULT.json
    coverage run --branch --parallel-mode --source=src --omit='*/tests/*' verification/make_scripted_records.py SPORT FOLDER 1
    coverage run --branch --parallel-mode --source=src --omit='*/tests/*' verification/check_scripted_records.py SPORT FOLDER RESULT.json
    coverage run --branch --parallel-mode --source=src --omit='*/tests/*' verification/check_round_trip.py DATA_DIR RESULT.json
    coverage combine
    coverage report

Results are in `results/`.
