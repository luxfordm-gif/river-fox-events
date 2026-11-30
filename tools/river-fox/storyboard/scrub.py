#!/usr/bin/env python3
"""Scrubber files for the check page's storyboard step (page-template.html, [data-scrub]).

    python3 tools/river-fox/storyboard/scrub.py VIDEO --out page/img/scrub --cuts 9.67

VIDEO is the clean cut with no words on it (the plate), so the pop-up frames show the picture
and words don't count as change. Writes OUT.jpg (one small frame every --step seconds, 10 across)
and OUT.json: frames, step, duration, cols, cuts, quiet stretches, and "change" per step.

Change = how different each frame is from the one half a second later, on a small grey copy, so
slow light and camera noise count for little and real work in the picture counts. Never compared
across a cut (--cuts, in seconds of the video). Quiet = a one-second average under a third of the
busiest level for at least 1.2s; stretches less than 0.6s apart read as one.
"""
import argparse, json, subprocess
import numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("--out", required=True, help="path without extension, e.g. page/img/scrub")
ap.add_argument("--cuts", default="", help="cut times in seconds, comma separated")
ap.add_argument("--step", type=float, default=0.2, help="seconds between frames (default 0.2)")
a = ap.parse_args()

TW, TH, COLS = 180, 320, 10               # 9:16 frames; the page shows them at 136 to 180 wide
fps = eval(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=r_frame_rate",
                           "-of", "csv=p=0", a.video], capture_output=True, text=True, check=True).stdout.strip())
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", a.video, "-vf", f"scale={TW}:{TH}:flags=area",
                      "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
big = np.frombuffer(raw, np.uint8).reshape(-1, TH, TW, 3)
n = len(big)
every = max(1, round(a.step * fps))
picks = list(range(0, n, every))

rows = -(-len(picks) // COLS)
sheet = Image.new("RGB", (COLS * TW, rows * TH))
for i, f in enumerate(picks):
    sheet.paste(Image.fromarray(big[f]), ((i % COLS) * TW, (i // COLS) * TH))
sheet.save(a.out + ".jpg", quality=62, optimize=True, progressive=True)

cuts = [round(float(c) * fps) for c in a.cuts.split(",") if c.strip()]
grey = big.astype(np.float32).mean(axis=3)[:, ::4, ::4]
gap = max(1, round(fps / 2))
def shot_end(i): return min([c - 1 for c in cuts if c > i] + [n - 1])
def shot_start(i): return max([c for c in cuts if c <= i] + [0])
def diff(i):
    j = min(i + gap, shot_end(i))
    if j - i < gap: i = max(shot_start(i), j - gap)   # near a cut or the end: look back instead
    return float(np.abs(grey[j] - grey[i]).mean())
d = [diff(i) for i in range(n)]
per = [float(np.mean(d[f:f + every])) for f in picks]
top = float(np.percentile(per, 97)) or 1.0
norm = [min(1.0, v / top) for v in per]

roll = np.convolve(norm, np.ones(5) / 5, mode="same")
quiet, start = [], None
for i, v in enumerate(list(roll) + [1.0]):
    if v < 0.34 and start is None: start = i
    if v >= 0.34 and start is not None:
        if (i - start) * a.step >= 1.2: quiet.append([round(start * a.step, 1), round(i * a.step, 1)])
        start = None
merged = []
for q in quiet:
    if merged and q[0] - merged[-1][1] <= 0.6: merged[-1][1] = q[1]
    else: merged.append(q)

json.dump({"frames": len(picks), "step": a.step, "duration": round(n / fps, 2), "cols": COLS,
           "cuts": [round(c / fps, 2) for c in cuts], "quiet": merged,
           "change": [round(v, 3) for v in norm]}, open(a.out + ".json", "w"))
print(f"{len(picks)} frames, {round(n / fps, 2)}s, quiet: {merged}")
print(f"wrote {a.out}.jpg and {a.out}.json")
