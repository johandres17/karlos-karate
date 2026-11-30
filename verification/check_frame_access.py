from __future__ import annotations

import hashlib
import json
import os
import platform
import random
import sys
import time
from pathlib import Path
from unittest.mock import MagicMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import cv2
import numpy as np
import PySide6
from PySide6.QtCore import QCoreApplication

APP = QCoreApplication.instance() or QCoreApplication([])

import karlos_core.controllers.video_manager as video_manager
from karlos_core.models.technique import VideoConfig

video_manager.QMediaPlayer = MagicMock()
video_manager.QAudioOutput = MagicMock()

CONFIG = VideoConfig(speed_options=[0.5, 1.0, 2.0], speed_labels=["0.5x", "1x", "2x"],
                     default_speed_index=1, wheel_step_small=1, wheel_step_medium=5,
                     wheel_step_large=10, wheel_threshold_small=120,
                     wheel_threshold_medium=360, wheel_threshold_large=720)
SEED = 20260929


def digest(image) -> str | None:
    return None if image is None else hashlib.md5(np.ascontiguousarray(image).tobytes()).hexdigest()


def summary(values):
    if not values:
        return None
    a = np.asarray(values, float)
    return {"n": int(a.size), "median": float(np.median(a)), "p25": float(np.percentile(a, 25)),
            "p75": float(np.percentile(a, 75)), "p95": float(np.percentile(a, 95)),
            "max": float(a.max()), "mean": float(a.mean())}


def navigate(path: str, rng: random.Random):
    vm = video_manager.VideoManager(CONFIG)
    t = time.perf_counter()
    if not vm.load(path):
        return None
    load_ms = (time.perf_counter() - t) * 1000
    n = vm.total_frames
    log = []

    def record(kind, expected, call):
        t0 = time.perf_counter()
        call()
        ms = (time.perf_counter() - t0) * 1000
        log.append({"kind": kind, "expected": int(expected), "shown": int(vm.current_frame),
                    "md5": digest(vm.current_bgr), "ms": ms})

    for target in rng.sample(range(n), 50):
        record("seek", target, lambda target=target: vm.goto(target))
    for _ in range(10):
        s = rng.randrange(31, n - 32)
        record("seek", s, lambda s=s: vm.goto(s))
        for i in range(1, 31):
            record("forward_step", s + i, lambda: vm.step(1))
        for i in range(29, -31, -1):
            record("backward_step", s + i, lambda: vm.step(-1))
    for _ in range(5):
        s = rng.randrange(40, n - 100)
        record("seek", s, lambda s=s: vm.goto(s))
        for i in range(1, 6):
            record("backward_step", s - i, lambda: vm.step(-1))
        for i in range(4, -1, -1):
            record("forward_step", s - i, lambda: vm.step(1))
        base = vm.current_frame
        vm._playing = True
        vm._play_start_frame = base
        for k in range(1, 61):
            vm._play_epoch = time.monotonic() - (k + 0.5) / vm.fps
            record("playback", base + k, vm._advance)
        vm.stop()
        end = vm.current_frame
        for i in range(1, 11):
            record("backward_step_after_playback", end - i, lambda: vm.step(-1))
        for i in range(9, -1, -1):
            record("forward_step_after_playback", end - i, lambda: vm.step(1))
    for _ in range(5):
        s = rng.randrange(200, n - 200)
        record("seek", s, lambda s=s: vm.goto(s))
        for i in range(1, 121):
            record("backward_step_sweep", s - i, lambda: vm.step(-1))
        s = rng.randrange(200, n - 200)
        record("seek", s, lambda s=s: vm.goto(s))
        for i in range(1, 121):
            record("forward_step_sweep", s + i, lambda: vm.step(1))
    info = {"container_frames": n, "fps": vm.fps, "load_time_ms": load_ms,
            "max_cache_mb": vm._CACHE_MAX_BYTES / 2**20}
    vm.release()
    return info, log


def reference(path: str, wanted: set[int]):
    cap = cv2.VideoCapture(path)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    hashes, i = {}, 0
    t = time.perf_counter()
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i in wanted:
            hashes[i] = digest(frame)
        i += 1
    cap.release()
    return hashes, i, (width, height), time.perf_counter() - t


def main():
    if len(sys.argv) < 3:
        sys.exit("usage: python check_frame_access.py RESULTS.json VIDEO [VIDEO ...]")
    out = Path(sys.argv[1])
    results = {"environment": {"python": platform.python_version(), "opencv": cv2.__version__,
                               "pyside6": PySide6.__version__, "numpy": np.__version__,
                               "machine": platform.machine(), "system": platform.platform(), "seed": SEED},
               "videos": {}}
    for k, path in enumerate(sys.argv[2:], 1):
        label = f"Video_{k:02d}"
        outcome = navigate(path, random.Random(SEED + k - 1))
        if outcome is None:
            results["videos"][label] = {"error": "could not be opened"}
            continue
        info, log = outcome
        wanted = set()
        for r in log:
            wanted.update({r["expected"] - 1, r["expected"], r["expected"] + 1})
        ref, sequential, (width, height), seconds = reference(path, wanted)
        failures, identical_neighbours = [], 0
        for r in log:
            e = r["expected"]
            r["identical"] = r["shown"] == e and r["md5"] is not None and r["md5"] == ref.get(e)
            if ref.get(e) is not None and (ref.get(e) == ref.get(e - 1) or ref.get(e) == ref.get(e + 1)):
                identical_neighbours += 1
            if not r["identical"]:
                failures.append({"kind": r["kind"], "expected": e, "shown": r["shown"]})
        by_kind = {}
        for r in log:
            by_kind.setdefault(r["kind"], []).append(r)
        results["videos"][label] = {
            **info, "sequentially_decoded_frames": sequential, "width": width, "height": height,
            "sequential_decoding_s": seconds, "checks": len(log), "identical": sum(r["identical"] for r in log),
            "distinct_positions": len({r["expected"] for r in log}),
            "identical_neighbour_frames": identical_neighbours, "failures": failures[:50],
            "response_times_ms": {kind: summary([r["ms"] for r in rs]) for kind, rs in by_kind.items()},
            "identical_by_request_type": {kind: [sum(r["identical"] for r in rs), len(rs)]
                                          for kind, rs in by_kind.items()},
        }
        v = results["videos"][label]
        print(f"{label}: {v['identical']}/{v['checks']} identical, {width}x{height}, "
              f"{info['container_frames']} frames", flush=True)
        out.write_text(json.dumps(results, indent=1), encoding="utf-8")
    done = [v for v in results["videos"].values() if "checks" in v]
    results["total"] = {"files": len(done), "requests": sum(v["checks"] for v in done),
                        "identical": sum(v["identical"] for v in done),
                        "distinct_positions": sum(v["distinct_positions"] for v in done)}
    out.write_text(json.dumps(results, indent=1), encoding="utf-8")
    print("total:", results["total"])


if __name__ == "__main__":
    main()
