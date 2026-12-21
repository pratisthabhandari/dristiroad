"""
Small helpers that make short, browser-playable video clips (H.264 MP4) with ffmpeg.

OpenCV's own video writer produces MP4 files that most browsers refuse to play, so clips are encoded
with ffmpeg instead. ffmpeg comes with the pip package imageio-ffmpeg:   pip install imageio-ffmpeg
"""
import shutil
import subprocess
from pathlib import Path

_ENCODE = ["-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]


def ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        exe = shutil.which("ffmpeg")
        if exe:
            return exe
        raise RuntimeError("ffmpeg was not found. Install it with:  pip install imageio-ffmpeg")


def _run(cmd, data=None):
    done = subprocess.run(cmd, input=data, capture_output=True)
    if done.returncode != 0:
        raise RuntimeError("ffmpeg failed: " + done.stderr.decode(errors="replace")[-400:])


def cut_clip(src, start_s: float, duration_s: float, out_path) -> None:
    """Cut [start, start + duration] out of a video file and save it as a small H.264 MP4."""
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    _run([ffmpeg_exe(), "-y", "-loglevel", "error", "-ss", f"{max(0.0, start_s):.2f}", "-i", str(src),
          "-t", f"{duration_s:.2f}", "-vf", "scale='min(1280,iw)':-2", *_ENCODE, str(out_path)])


def encode_jpegs(jpegs: list[bytes], fps: float, out_path) -> None:
    """Turn a list of JPEG frames (bytes) into an H.264 MP4. Used by the live camera script."""
    if not jpegs:
        raise ValueError("no frames to encode")
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    _run([ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", f"{fps:g}", "-vcodec", "mjpeg",
          "-i", "-", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", *_ENCODE, str(out_path)], data=b"".join(jpegs))