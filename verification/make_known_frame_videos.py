from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np

SEED = 20261207
NBITS = 20
ENCODERS = {"h264": "libx264", "hevc": "libx265"}
RATES = {"cfr2997": "30000/1001", "cfr25": "25", "cfr5994": "60000/1001", "vfr": "30000/1001",
         "jitter": "30000/1001", "vfr2": "30000/1001"}
SETPTS = {"vfr": "setpts=(N+floor(N/97)+0.3*sin(N*0.7))*1001/30000/TB",
          "jitter": "settb=1/90000,setpts=(N+0.15*sin(N*0.7))*3003",
          "vfr2": "setpts=(N+floor(N/41)+2*floor(N/173))*1001/30000/TB"}
OTHER_TIMING = ("jitter", "vfr2")
FINE_TIME_BASE = ("jitter",)

CLIPS = {}
for _codec in ENCODERS:
    for _timing in ("cfr2997", "cfr25", "cfr5994", "vfr"):
        CLIPS[f"{_codec}_{_timing}_720p"] = (_codec, _timing, 1280, 720)
for _codec in ENCODERS:
    CLIPS[f"{_codec}_cfr2997_1080p"] = (_codec, "cfr2997", 1920, 1080)
for _codec in ENCODERS:
    for _timing in OTHER_TIMING:
        CLIPS[f"{_codec}_{_timing}_720p"] = (_codec, _timing, 1280, 720)


def code_bits(index: int) -> list[int]:
    parity = (index & 0xF) ^ ((index >> 4) & 0xF) ^ ((index >> 8) & 0xF) ^ ((index >> 12) & 0xF)
    value = (index << 4) | parity
    return [(value >> (NBITS - 1 - k)) & 1 for k in range(NBITS)]


def draw_code(image, index: int) -> None:
    height, width = image.shape[:2]
    block = width // NBITS
    for k, bit in enumerate(code_bits(index)):
        value = 255 if bit else 0
        image[0:block, k * block:(k + 1) * block] = value
        image[height - block:height, k * block:(k + 1) * block] = value


def read_code(image):
    height, width = image.shape[:2]
    block = width // NBITS
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    margin = block // 4
    copies = []
    for top in (0, height - block):
        bits = [int(gray[top + margin:top + block - margin,
                         k * block + margin:(k + 1) * block - margin].mean() >= 128)
                for k in range(NBITS)]
        value = int("".join(map(str, bits)), 2)
        index, parity = value >> 4, value & 0xF
        expected = (index & 0xF) ^ ((index >> 4) & 0xF) ^ ((index >> 8) & 0xF) ^ ((index >> 12) & 0xF)
        copies.append((index, expected == parity))
    if copies[0] != copies[1]:
        return None, "copies differ"
    if not copies[0][1]:
        return None, "parity"
    return copies[0][0], "ok"


class Frames:
    def __init__(self, width: int, height: int) -> None:
        rng = np.random.default_rng(SEED)
        coarse = rng.integers(0, 256, (height // 12, width // 12, 3), dtype=np.uint8)
        texture = cv2.resize(coarse, (width, height), interpolation=cv2.INTER_CUBIC).astype(np.int16)
        fine = rng.integers(-10, 11, (height, width, 3), dtype=np.int16)
        texture = np.clip(texture + fine, 0, 255).astype(np.uint8)
        self.tiled = np.tile(texture, (2, 2, 1))
        self.width, self.height = width, height

    def frame(self, index: int):
        y, x = (2 * index) % self.height, (3 * index) % self.width
        image = np.ascontiguousarray(self.tiled[y:y + self.height, x:x + self.width])
        draw_code(image, index)
        return image


def encode(ffmpeg: str, folder: Path, name: str, frames: int) -> dict:
    codec, timing, width, height = CLIPS[name]
    target = folder / f"{name}.mp4"
    rate = RATES[timing]
    command = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
               "-s", f"{width}x{height}", "-framerate", rate, "-i", "-"]
    if timing in SETPTS:
        command += ["-vf", SETPTS[timing], "-fps_mode", "vfr", "-video_track_timescale", "90000"]
        if timing in FINE_TIME_BASE:
            command += ["-enc_time_base", "1:90000"]
    else:
        command += ["-fps_mode", "cfr", "-r", rate]
    command += ["-c:v", ENCODERS[codec], "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target)]
    source = Frames(width, height)
    started = time.time()
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    for index in range(frames):
        process.stdin.write(source.frame(index).tobytes())
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError(f"ffmpeg failed on {name}")
    return {"codec": codec, "encoder": ENCODERS[codec], "timing": timing, "width": width,
            "height": height, "frames": frames, "seconds": round(time.time() - started, 1),
            "command": ["ffmpeg"] + command[1:-1] + [target.name]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--frames", type=int, default=6000)
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--with-1080p", action="store_true")
    parser.add_argument("--with-other-timing", action="store_true")
    options = parser.parse_args()
    if not 0 < options.frames < 2 ** 16:
        sys.exit("the code holds 16 bits: use between 1 and 65535 frames")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        sys.exit("ffmpeg was not found on the PATH")
    folder = Path(options.folder)
    folder.mkdir(parents=True, exist_ok=True)
    names = options.only or [n for n, clip in CLIPS.items()
                             if (options.with_1080p or not n.endswith("1080p"))
                             and (options.with_other_timing or clip[1] not in OTHER_TIMING)]
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    version = subprocess.run([ffmpeg, "-version"], capture_output=True, text=True).stdout.splitlines()[0]
    for name in names:
        manifest[name] = {"ffmpeg": version, "seed": SEED, **encode(ffmpeg, folder, name, options.frames)}
        print(name, manifest[name]["seconds"], "s", flush=True)
        manifest_path.write_text(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
