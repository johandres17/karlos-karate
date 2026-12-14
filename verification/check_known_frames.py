from __future__ import annotations

import bisect
import collections
import json
import platform
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_frame_access as access

import cv2
import numpy as np
import PySide6

from karlos_core.utils import frecuencia
from make_known_frame_videos import read_code

DIRECT_SEEKS = 600
DIRECT_SEED = 20261207


def pattern(image):
    return None if image is None else read_code(image)[0]


access.digest = pattern


def tool(name: str) -> str:
    found = shutil.which(name)
    if not found:
        sys.exit(f"{name} was not found on the PATH")
    return found


def requests(path: str, position: int):
    outcome = access.navigate(path, random.Random(access.SEED + position - 1))
    if outcome is None:
        return None
    info, log = outcome
    kinds: dict[str, dict[str, int]] = {}
    offsets: collections.Counter = collections.Counter()
    for entry in log:
        kind = kinds.setdefault(entry["kind"], {"n": 0, "correct": 0})
        kind["n"] += 1
        read = entry["md5"]
        if read == entry["expected"]:
            kind["correct"] += 1
        else:
            offsets["unreadable" if read is None else str(read - entry["expected"])] += 1
    return info, {
        "total": len(log),
        "correct": sum(k["correct"] for k in kinds.values()),
        "reported_as_requested": sum(e["shown"] == e["expected"] for e in log),
        "by_kind": kinds,
        "offsets_of_the_failures": dict(sorted(offsets.items()))}


def sequential_opencv(path: str) -> dict:
    cap = cv2.VideoCapture(path)
    frames = correct = 0
    while True:
        ok, image = cap.read()
        if not ok:
            break
        correct += pattern(image) == frames
        frames += 1
    cap.release()
    return {"frames": frames, "correct": int(correct)}


def sequential_ffmpeg(path: str, width: int, height: int) -> dict:
    process = subprocess.Popen([tool("ffmpeg"), "-v", "error", "-i", path, "-an", "-fps_mode", "passthrough",
                                "-enc_time_base", "demux", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                               stdout=subprocess.PIPE)
    size = width * height
    frames = correct = 0
    while True:
        data = process.stdout.read(size)
        if len(data) < size:
            break
        correct += pattern(np.frombuffer(data, np.uint8).reshape(height, width)) == frames
        frames += 1
    process.wait()
    return {"frames": frames, "correct": int(correct)}


def packets(path: str):
    out = subprocess.run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "packet=pts_time,flags", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout
    rows = sorted((float(a), "K" in b) for a, b in (line.split(",")[:2] for line in out.splitlines() if line.strip()))
    return [t for t, _ in rows], [i for i, (_, key) in enumerate(rows) if key]


def number(t: float, fps: float) -> int:
    return int(fps * t + 0.5)


def predicted_frame(target: int, fps: float, times: list[float], keys: list[int]):
    if target <= 0:
        return 0
    key_times = [times[k] for k in keys]
    first = number(times[0], fps)
    back = 16
    while True:
        earlier = max(target - back, 0)
        landed = keys[max(bisect.bisect_right(key_times, times[0] + earlier / fps + 1e-9) - 1, 0)]
        if target == 1:
            return landed + 1
        estimate = number(times[landed], fps) - first
        if estimate < 0 or estimate > target - 1:
            if earlier == 0:
                return None
            back = back * 2 if back < 16 else back * 3 // 2
            continue
        return landed + target - estimate


def direct_seeks(path: str, fps: float, times: list[float], keys: list[int]) -> dict:
    rng = random.Random(DIRECT_SEED)
    targets = sorted(rng.sample(range(10, len(times) - 10), min(DIRECT_SEEKS, len(times) - 20)))
    cap = cv2.VideoCapture(path)
    observed: collections.Counter = collections.Counter()
    predicted: collections.Counter = collections.Counter()
    reported = agree = 0
    for target in targets:
        cap.set(cv2.CAP_PROP_POS_FRAMES, target)
        reported += int(cap.get(cv2.CAP_PROP_POS_FRAMES)) == target
        ok, image = cap.read()
        shown = pattern(image) if ok else None
        expected = predicted_frame(target, fps, times, keys)
        observed["unreadable" if shown is None else str(shown - target)] += 1
        predicted["none" if expected is None else str(expected - target)] += 1
        agree += shown == expected
    cap.release()
    return {"total": len(targets), "reported_as_requested": reported,
            "offsets": dict(sorted(observed.items())),
            "predicted_offsets": dict(sorted(predicted.items())),
            "prediction_agrees": agree}


def timing(path: str, fps: float, times: list[float], keys: list[int]) -> dict:
    measured = frecuencia.medir(path)
    first = number(times[0], fps)
    displaced = [i for i, t in enumerate(times) if number(t, fps) - first != i]
    deviation = [abs((t - times[0]) - i / fps) for i, t in enumerate(times)]
    result = {"packets_from_ffprobe": len(times),
              "displaced_frames_from_ffprobe": len(displaced),
              "displaced_key_frames_from_ffprobe": len(set(displaced) & set(keys)),
              "largest_difference_s_from_ffprobe": max(deviation),
              "mean_difference_s_from_ffprobe": sum(deviation) / len(deviation)}
    if measured is None:
        return {"measured": False, "flagged": False, **result}
    return {"measured": True, "flagged": measured.variable, "method": measured.metodo,
            "frames_measured": measured.medidos, "displaced_frames": measured.descolocados,
            "key_frames": measured.claves, "displaced_key_frames": measured.claves_descolocadas,
            "largest_difference_s": measured.desvio_max_s,
            "agrees_with_ffprobe": (measured.medidos == len(times)
                                    and measured.descolocados == len(displaced)
                                    and measured.claves_descolocadas == len(set(displaced) & set(keys))),
            **result}


def main():
    if len(sys.argv) < 3:
        sys.exit("usage: python check_known_frames.py RESULTS.json CLIP [CLIP ...]")
    out = Path(sys.argv[1])
    results = {"environment": {"python": platform.python_version(), "opencv": cv2.__version__,
                               "pyside6": PySide6.__version__, "numpy": np.__version__,
                               "machine": platform.machine(), "system": platform.platform(),
                               "seed": access.SEED, "direct_seek_seed": DIRECT_SEED,
                               "ffmpeg": subprocess.run([tool("ffmpeg"), "-version"], capture_output=True,
                                                        text=True).stdout.splitlines()[0]},
               "clips": {}}
    for position, path in enumerate(sys.argv[2:], 1):
        name = Path(path).stem
        started = time.time()
        outcome = requests(path, position)
        if outcome is None:
            results["clips"][name] = {"error": "could not be opened"}
            continue
        info, summary = outcome
        cap = cv2.VideoCapture(path)
        width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()
        times, keys = packets(path)
        clip = {"frames_reported": info["container_frames"], "fps_reported": info["fps"],
                "width": width, "height": height, "requests": summary,
                "sequential": {"opencv": sequential_opencv(path),
                               "ffmpeg": sequential_ffmpeg(path, width, height)},
                "timing": timing(path, info["fps"], times, keys),
                "direct_seeks": direct_seeks(path, info["fps"], times, keys),
                "seconds": round(time.time() - started, 1)}
        results["clips"][name] = clip
        print(f"{name}: {summary['correct']}/{summary['total']} requests returned the requested frame; "
              f"sequential {clip['sequential']['opencv']['correct']}/{clip['sequential']['opencv']['frames']} "
              f"(OpenCV), {clip['sequential']['ffmpeg']['correct']}/{clip['sequential']['ffmpeg']['frames']} "
              f"(ffmpeg); timing check: {'VARIABLE' if clip['timing']['flagged'] else 'constant'}, "
              f"{clip['timing'].get('displaced_frames', '?')} displaced frames; direct seeks predicted "
              f"{clip['direct_seeks']['prediction_agrees']}/{clip['direct_seeks']['total']}", flush=True)
        out.write_text(json.dumps(results, indent=1), encoding="utf-8")
    clips = [c for c in results["clips"].values() if "requests" in c]
    failing = sorted(n for n, c in results["clips"].items() if "requests" in c
                     and c["requests"]["correct"] < c["requests"]["total"])
    flagged = sorted(n for n, c in results["clips"].items() if "timing" in c and c["timing"]["flagged"])
    sequential = all(c["sequential"][d]["correct"] == c["sequential"][d]["frames"] == c["frames_reported"]
                     for c in clips for d in ("opencv", "ffmpeg"))
    results["total"] = {
        "clips": len(clips),
        "requests": sum(c["requests"]["total"] for c in clips),
        "correct": sum(c["requests"]["correct"] for c in clips),
        "reported_as_requested": sum(c["requests"]["reported_as_requested"] for c in clips),
        "clips_with_failures": failing, "clips_flagged_by_the_timing_check": flagged,
        "sequential_decoding_correct": sequential,
        "timing_check_agrees_with_ffprobe": all(c["timing"].get("agrees_with_ffprobe") for c in clips),
        "direct_seeks": sum(c["direct_seeks"]["total"] for c in clips),
        "direct_seeks_predicted": sum(c["direct_seeks"]["prediction_agrees"] for c in clips)}
    out.write_text(json.dumps(results, indent=1), encoding="utf-8")
    total = results["total"]
    print(f"total: {total['correct']}/{total['requests']} requests returned the requested frame; "
          f"clips with failures: {', '.join(failing) or 'none'}; "
          f"clips flagged by the timing check: {', '.join(flagged) or 'none'}")
    sys.exit(0 if sequential and set(failing) <= set(flagged) else 1)


if __name__ == "__main__":
    main()
