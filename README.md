# Karlos Karate

Karlos Karate is an open-source desktop application for time-motion and technical-tactical annotation of karate bouts (kumite). The analyst steps through the video frame by frame and annotates it from the keyboard; effective bout time, score and penalty counts are recalculated from the annotations after every edit. Version 1.2 is the version described in the article submitted to SoftwareX.

## Installation

Packaged builds for macOS (Apple silicon, macOS 13 or later) and Windows (10 or later) are attached to each [release](https://github.com/johandres17/karlos-karate/releases). They run without a Python installation. See [INSTALL.md](INSTALL.md) for the first launch on each system.

From source, with Python 3.11 or later:

    git clone https://github.com/johandres17/karlos-karate.git
    cd karlos-karate
    python -m venv .venv
    source .venv/bin/activate          # on Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    cd src
    python -m karlos_ediciones.karate

## Quick start

No recording is needed to try the program: `python examples/make_sample_video.py sample_bout.mp4` writes a short video in which every frame shows its own number.

1. Start the program, choose a mode, open the folder with the video and select the bout.
2. Mark the start of the bout with `F` and its end with `G`.
3. Choose the athlete with `A` (AKA) or `B` (AO).
4. Move with `Space` (play and pause) and `J` and `L` (one frame back and forward).
5. In the combined mode, press `I` at the first frame of an action, answer the questions with the number keys and press `O` at its last frame. In the time-motion mode, keys `1` to `4` mark the start of each state.
6. Export with `Ctrl+S` (XLSX workbook and CSV). Sessions are saved automatically in a `.karlos_sessions` folder next to the video.

## Repository contents

- `src/`: source code (`karlos_core`, `karlos_karate`, `karlos_ediciones`) and tests.
- `docs/`: architecture, data formats and the evaluator manual (in Portuguese).
- `examples/`: the illustrative bout records and a sample video generator.
- `verification/`: the three checks reported in the article.

## Tests

    pip install pytest pypdf
    cd src
    QT_QPA_PLATFORM=offscreen python -m pytest karlos_core/tests

Without bout recordings the expected result is 774 passed, 40 skipped.

## Licence and citation

GNU Affero General Public License v3.0 (see `LICENSE.txt`). To cite the software, use `CITATION.cff`.
