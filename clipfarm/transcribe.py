"""Transcribe with faster-whisper. Word-level timestamps. Cached to JSON."""
import json
from pathlib import Path

from . import config


def transcribe(video_path: Path, video_id: str) -> dict:
    """Returns {"segments": [{start, end, text, words: [{word, start, end}]}]}"""
    config.ensure_dirs()
    cache_file = config.CACHE_DIR / f"{video_id}.transcript.json"
    if cache_file.exists():
        return json.loads(cache_file.read_text())

    from faster_whisper import WhisperModel  # lazy import: slow

    model = WhisperModel(
        config.WHISPER_MODEL,
        device=config.WHISPER_DEVICE,
        compute_type=config.WHISPER_COMPUTE,
    )
    segments_iter, _info = model.transcribe(
        str(video_path),
        word_timestamps=True,
        vad_filter=True,
    )

    segments = []
    for seg in segments_iter:
        segments.append({
            "start": round(seg.start, 3),
            "end": round(seg.end, 3),
            "text": seg.text.strip(),
            "words": [
                {"word": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)}
                for w in (seg.words or [])
            ],
        })

    result = {"segments": segments}
    cache_file.write_text(json.dumps(result, indent=2))
    return result


def words_in_range(transcript: dict, start: float, end: float) -> list[dict]:
    """All words whose midpoint falls inside [start, end]."""
    out = []
    for seg in transcript["segments"]:
        for w in seg["words"]:
            mid = (w["start"] + w["end"]) / 2
            if start <= mid <= end:
                out.append(w)
    return out
