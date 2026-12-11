from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

FPS = 30000 / 1001
WIDTH, HEIGHT = 960, 540
FRAMES = 900


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("sample_bout.mp4")
    frames = int(sys.argv[2]) if len(sys.argv) > 2 else FRAMES
    fps = float(sys.argv[3]) if len(sys.argv) > 3 else FPS
    out.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), fps, (WIDTH, HEIGHT))
    if not writer.isOpened():
        sys.exit("the video writer could not be opened")
    for i in range(frames):
        frame = np.full((HEIGHT, WIDTH, 3), (34, 30, 28), np.uint8)
        x = int(80 + (WIDTH - 160) * i / max(frames - 1, 1))
        cv2.rectangle(frame, (60, HEIGHT - 60), (WIDTH - 60, HEIGHT - 50), (90, 90, 90), -1)
        cv2.rectangle(frame, (x - 6, HEIGHT - 75), (x + 6, HEIGHT - 35), (60, 160, 230), -1)
        cv2.putText(frame, f"frame {i}", (60, 120), cv2.FONT_HERSHEY_SIMPLEX, 2.2, (240, 240, 240), 3, cv2.LINE_AA)
        cv2.putText(frame, f"{i / fps:7.3f} s", (60, 200), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (170, 170, 170), 2,
                    cv2.LINE_AA)
        writer.write(frame)
    writer.release()
    print(f"{out}: {frames} frames at {fps:.3f} frames/s")


if __name__ == "__main__":
    main()
