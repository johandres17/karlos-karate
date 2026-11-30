# Architecture

Karlos Karate Software is a desktop application written in Python, with PySide6 (Qt 6) for the interface and
OpenCV for video decoding. The source is organised in three packages.

![Architecture](images/architecture.png)

## Packages

| Package | Role |
|---|---|
| `karlos_core` | Everything that does not depend on the sport: video access, annotation controllers, session storage, derivation of temporal states and interface. |
| `karlos_karate` | The sport pack for kumite: question tree, scoring table and penalty ladder of the 2026 World Karate Federation rules, CSV format, exports and reports. |
| `karlos_ediciones` | The launcher. `karlos_ediciones.karate` registers the kumite pack and starts the program. |

The core never imports the sport pack. It reaches it through a typed interface, the `SportPack` protocol
(`karlos_core/deporte.py`), and a registry (`karlos_core/catalogo.py`). The test
`karlos_core/tests/test_arquitectura.py` parses the source tree and fails if the core imports the pack. The
separation is not complete: the same test lists the karate-specific branches that remain in the core.

## karlos_core

| Folder or module | Contents |
|---|---|
| `models/` | `annotation.py` (one annotation), `state.py` (bout session and annotation state machine), `fases.py` (temporal states and their derivation from a combined record), `technique.py` (taxonomy and scoring rules), `asaltos.py` (rounds, for sports that have them), `regras.py` (rule checks). |
| `controllers/` | `video_manager.py` (decoding, frame cache, exact seeking), `paso_sostenido.py` (frame stepping while a key is held), `annotation_controller.py` and the mixins in `anotador/` (annotation flow by mode), `session_manager.py` (session files and backups), `undo_commands.py`, `shortcut_controller.py`, `foul_controller.py`. |
| `views/` | Main window, video panel, timeline and zoom bar, question panel, state panel, annotation record, bout list, dialogs and theme. |
| `utils/` | Translations (`i18n.py`), configuration loading, logging and resource paths. |
| `deporte.py`, `catalogo.py`, `formato.py` | The `SportPack` and `Salidas` protocols, the registry of sport packs and the constants of the session format. |
| `tiempo_movimiento.py`, `informe_tecnico.py` | Time-motion and technical-tactical summaries shown on screen and written to the workbook. |

## karlos_karate

| Module | Contents |
|---|---|
| `pack.py` | `KaratePack`, the implementation of `SportPack` for kumite. |
| `karate_config.py` | Categories, techniques, target levels, scoring rules, penalties and the grouping threshold of the derived states. |
| `guided_tree.py` | The question tree of the technical-tactical and combined modes. |
| `csv_combate.py` | The 23-column CSV: writing, reading back and the derived columns. |
| `export_manager.py` | The XLSX workbook. |
| `match_report.py`, `pdf_report_generator.py`, `relatorio_treinador.py`, `metricas_combate.py` | The on-screen report, the PDF report and their metrics. |
| `salidas.py` | `SalidasKarate`, which gives the core access to the outputs above. |

## Conventions

- **Frames.** Annotations store frame numbers. A state lasts from its first frame to its last, both included, so
  its duration is (last − first + 1) / fps. The duration of an action and elapsed times use the difference
  between frame numbers.
- **Passes.** One athlete is annotated per pass. Referee stoppages are marked in each pass, so each athlete's
  record has its own effective bout time.
- **Recalculation.** Scores, penalty counts and effective bout time are not stored as counters. They are
  recalculated from the annotation table for every view and export.
- **Derived temporal states.** From a combined record, the intervals of attacks, defensive actions, clinches and
  unidentifiable actions of one athlete are joined when the next one starts no more than 2 s after the previous
  one ends. A feint just before an exchange is joined to it. Stoppages take precedence over every other state and
  the remaining time is preparatory activity. An unidentifiable action recorded because of a video fault becomes
  unobservable time.
- **Frame access.** While a key is held, the application sets the stepping rate. Short forward steps are decoded
  sequentially and recent frames are kept in a cache of 96 to 384 MB, depending on the memory of the machine.
  After a seek, the position reported by the decoder is compared with the frame requested, and a frame whose
  reported position differs is rejected.
- **Storage.** A session is saved two seconds after each change. It is written to a temporary file and then
  renamed, and the ten most recent versions are kept in `backups/`.

## Tests, builds and continuous integration

The pytest suite is in `src/karlos_core/tests`. Three GitHub Actions workflows (`.github/workflows/`) run the
cases that need no video on every push and build the macOS DMG and the Windows ZIP with PyInstaller for each
release. The packaged
program accepts `--diagnostico`, which checks video decoding and, when the environment variable
`KARLOS_DIAG_VIDEO` names a video file, exact seeking in that file.
