"""Central config. Everything overridable via env vars."""
import os
from pathlib import Path

# Load .env from project root if present, without requiring python-dotenv
_env_file = Path(__file__).parent.parent / ".env"
if _env_file.exists():
    for _line in _env_file.read_text().splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _, _v = _line.partition("=")
            os.environ.setdefault(_k.strip(), _v.strip())

# --- Paths ---
WORK_DIR = Path(os.getenv("CLIPFARM_WORK_DIR", "./workspace")).resolve()
DOWNLOADS_DIR = WORK_DIR / "downloads"
CLIPS_DIR = WORK_DIR / "clips"
CACHE_DIR = WORK_DIR / "cache"

# --- Ollama ---
OLLAMA_HOST = os.getenv("CLIPFARM_OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("CLIPFARM_OLLAMA_MODEL", "qwen2.5:1.5b")

# --- Whisper (faster-whisper) ---
WHISPER_MODEL = os.getenv("CLIPFARM_WHISPER_MODEL", "small")  # tiny/base/small/medium/large-v3
WHISPER_DEVICE = os.getenv("CLIPFARM_WHISPER_DEVICE", "auto")  # "cpu", "cuda", "auto"
WHISPER_COMPUTE = os.getenv("CLIPFARM_WHISPER_COMPUTE", "int8")

# --- Clip constraints ---
MIN_CLIP_SECONDS = float(os.getenv("CLIPFARM_MIN_CLIP", "20"))
MAX_CLIP_SECONDS = float(os.getenv("CLIPFARM_MAX_CLIP", "75"))
DEFAULT_MAX_CLIPS = int(os.getenv("CLIPFARM_MAX_CLIPS", "5"))

# --- Output video ---
OUT_WIDTH = 1080
OUT_HEIGHT = 1920
OUT_FPS_FALLBACK = 30

# --- Reframe (face tracking) ---
FACE_DETECT_EVERY_N_FRAMES = 3      # detect every Nth frame, interpolate between
CROP_SMOOTHING_ALPHA = 0.08         # EMA: lower = smoother, laggier
CROP_DEAD_ZONE_FRAC = 0.04          # ignore face drift within this fraction of width
CROP_SNAP_THRESHOLD_FRAC = 0.22     # jump > this fraction of width = scene cut -> snap

# --- Captions ---
CAPTION_MAX_WORDS_PER_GROUP = 4
CAPTION_MAX_GAP_SECONDS = 0.6
CAPTION_FONT = os.getenv("CLIPFARM_CAPTION_FONT", "Arial Black")
CAPTION_FONT_SIZE = 88
CAPTION_HIGHLIGHT_COLOR = "&H00FFD24D&"   # ASS BGR — warm yellow
CAPTION_BASE_COLOR = "&H00FFFFFF&"        # white
CAPTION_OUTLINE_COLOR = "&H00000000&"     # black


def ensure_dirs():
    for d in (WORK_DIR, DOWNLOADS_DIR, CLIPS_DIR, CACHE_DIR):
        d.mkdir(parents=True, exist_ok=True)
