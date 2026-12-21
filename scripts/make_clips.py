
import subprocess
from pathlib import Path

import imageio_ffmpeg
from pymongo import MongoClient

ROOT = Path(r"D:\dristiroad-data\raw\TAD\TAD-benchmark")
EVIDENCE = Path(__file__).resolve().parents[1] / "backend" / "uploads" / "evidence"
BEFORE_S, AFTER_S = 5, 5

alerts = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=5000)["dristiroad"].alerts
made = 0
for d in alerts.find({"source": "tad-test"}):
    if not d.get("snapshot"):
        continue
    out = (EVIDENCE / d["snapshot"]).with_suffix(".mp4")
    if out.exists():
        continue
    video = ROOT / d["source_video"]
    if not video.exists():
        print(f"source video not found: {video}")
        continue
    t = float(d["video_time_s"])
    start = max(0.0, t - BEFORE_S)
    cmd = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
        "-ss", str(start), "-i", str(video), "-t", str(t + AFTER_S - start),
        "-vf", "scale='trunc(min(960,iw)/2)*2':-2", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-an", "-movflags", "+faststart", str(out),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0 and out.exists():
        made += 1
        print("clip saved:", out.name)
    else:
        print(f"ffmpeg failed for {video.name}:\n{result.stderr}")
print(f"{made} clip(s) made in {EVIDENCE}")