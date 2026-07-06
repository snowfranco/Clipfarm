"""Download source video via yt-dlp. Caches by video ID."""
import json
from pathlib import Path

import yt_dlp
from yt_dlp.utils import DownloadError

from . import config

_BASE_OPTS = {
    "format": "bestvideo[height<=1080]+bestaudio/best[height<=1080]/best",
    "merge_output_format": "mp4",
    "quiet": True,
    "no_warnings": True,
}

# Tried in order until one succeeds. iOS/Android clients don't require a
# PO-token; browser-cookie fallbacks handle age-restricted/gated videos.
_STRATEGIES = [
    {**_BASE_OPTS, "extractor_args": {"youtube": {"player_client": ["ios"]}}},
    {**_BASE_OPTS, "extractor_args": {"youtube": {"player_client": ["android"]}}},
    {**_BASE_OPTS, "extractor_args": {"youtube": {"player_client": ["tv_embedded"]}}},
    {**_BASE_OPTS, "cookiesfrombrowser": ("chrome",)},
    {**_BASE_OPTS, "cookiesfrombrowser": ("firefox",)},
    {**_BASE_OPTS, "cookiesfrombrowser": ("safari",)},
]

_RETRY_SIGNALS = ("403", "Forbidden", "Operation not permitted", "Sign in", "format is not available")


def _attempt(url: str, ydl_opts: dict) -> dict:
    opts = {**ydl_opts, "outtmpl": str(config.DOWNLOADS_DIR / "%(id)s.%(ext)s")}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
        video_id = info["id"]
        video_path = config.DOWNLOADS_DIR / f"{video_id}.mp4"
        meta_path = config.DOWNLOADS_DIR / f"{video_id}.info.json"
        if not video_path.exists():
            ydl.download([url])
        meta = {
            "id": video_id,
            "title": info.get("title"),
            "channel": info.get("channel") or info.get("uploader"),
            "duration": info.get("duration"),
            "url": url,
        }
        meta_path.write_text(json.dumps(meta, indent=2))
    return {"video_path": video_path, **meta}


def download(url: str) -> dict:
    """Download video (<=1080p mp4) + metadata. Returns dict with paths and info."""
    config.ensure_dirs()
    last_exc = None
    for strategy in _STRATEGIES:
        try:
            return _attempt(url, strategy)
        except DownloadError as exc:
            if any(sig in str(exc) for sig in _RETRY_SIGNALS):
                last_exc = exc
                continue
            raise
    raise last_exc
