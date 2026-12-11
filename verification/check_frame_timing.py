from __future__ import annotations

import json
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import cv2

from karlos_core.utils import frecuencia


def as_dict(measured) -> dict:
    return {"frames_measured": measured.medidos, "frames_announced": measured.anunciados,
            "fps": measured.fps, "displaced_frames": measured.descolocados,
            "key_frames": measured.claves, "displaced_key_frames": measured.claves_descolocadas,
            "largest_difference_s": measured.desvio_max_s}


def stream_rates(path: str):
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    out = subprocess.run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=codec_name,r_frame_rate,avg_frame_rate", "-of", "json", path],
                         capture_output=True, text=True).stdout
    try:
        return json.loads(out)["streams"][0]
    except (ValueError, KeyError, IndexError):
        return None


def check(path: str) -> dict:
    started = time.perf_counter()
    by_packets = frecuencia.medir(path)
    seconds = time.perf_counter() - started
    by_decoding = frecuencia.medir_decodificando(path)
    if by_packets is None or by_decoding is None:
        return {"measured": False}
    result = {"measured": True, "variable": by_packets.variable,
              "jumps_at_risk": by_packets.salto_en_riesgo, "method": by_packets.metodo,
              "seconds": seconds, **as_dict(by_packets), "by_decoding": as_dict(by_decoding),
              "both_methods_agree": (by_packets.variable == by_decoding.variable
                                     and by_packets.descolocados == by_decoding.descolocados)}
    rates = stream_rates(path)
    if rates:
        result["ffprobe"] = rates
    return result


def main():
    if len(sys.argv) < 3:
        sys.exit("usage: python check_frame_timing.py RESULTS.json VIDEO [VIDEO ...]")
    out = Path(sys.argv[1])
    results = {"environment": {"python": platform.python_version(), "opencv": cv2.__version__,
                               "machine": platform.machine(), "system": platform.platform()},
               "videos": {}}
    for k, path in enumerate(sys.argv[2:], 1):
        label = f"Video_{k:02d}"
        r = check(path)
        results["videos"][label] = r
        if not r["measured"]:
            print(f"{label}: the frame times could not be read")
            continue
        state = "VARIABLE frame rate" if r["variable"] else "constant frame rate"
        print(f"{label}: {state}; {r['displaced_frames']} of {r['frames_measured']} frames displaced, "
              f"{r['displaced_key_frames']} of {r['key_frames']} key frames, largest difference "
              f"{r['largest_difference_s']:.4f} s; both methods agree: {r['both_methods_agree']}", flush=True)
    videos = results["videos"]
    unmeasured = [n for n, r in videos.items() if not r["measured"]]
    variable = [n for n, r in videos.items() if r.get("variable")]
    disagree = [n for n, r in videos.items() if r["measured"] and not r["both_methods_agree"]]
    results["total"] = {"videos": len(videos), "constant": len(videos) - len(variable) - len(unmeasured),
                        "variable": variable, "not_measured": unmeasured, "methods_disagree": disagree}
    out.write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(f"total: {results['total']['constant']} of {len(videos)} videos with constant frame rate; "
          f"variable: {', '.join(variable) or 'none'}; not measured: {', '.join(unmeasured) or 'none'}")
    sys.exit(1 if unmeasured or disagree else 0)


if __name__ == "__main__":
    main()
