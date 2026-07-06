"""ffmpeg operations: accurate clip cutting + final mux (captions burn-in,
audio from original clip, h264/aac for platform compatibility)."""
import shutil
import subprocess
from pathlib import Path


def _run(cmd: list[str]):
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg failed:\n{' '.join(cmd)}\n{res.stderr[-2000:]}")


def check_ffmpeg():
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg not found on PATH. Install it (brew install ffmpeg).")


def cut_clip(src: Path, start: float, end: float, out_path: Path) -> Path:
    """Frame-accurate cut (re-encode)."""
    _run([
        "ffmpeg", "-y",
        "-ss", f"{start:.3f}", "-to", f"{end:.3f}",
        "-i", str(src),
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        str(out_path),
    ])
    return out_path


def finalize(reframed_video: Path, audio_source: Path, ass_file: Path, out_path: Path) -> Path:
    """Burn captions onto reframed video, mux audio from the original clip."""
    ass_arg = str(ass_file).replace("\\", "/").replace(":", "\\:")
    encode_flags = [
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        "-shortest",
    ]
    inputs = [
        "ffmpeg", "-y",
        "-i", str(reframed_video),
        "-i", str(audio_source),
        "-map", "0:v:0", "-map", "1:a:0",
    ]
    try:
        _run(inputs + ["-vf", f"ass={ass_arg}"] + encode_flags + [str(out_path)])
    except RuntimeError as exc:
        if "No option name" not in str(exc) and "ass" not in str(exc).lower():
            raise
        print("      [warn] libass not in this ffmpeg build — captions skipped.")
        print("             Fix: brew install libass && brew reinstall --build-from-source ffmpeg")
        _run(inputs + encode_flags + [str(out_path)])
    return out_path
