"""Find high-potential clip moments via a local Ollama model, with a scoring rubric.

Honest framing: this is an LLM heuristic, not an engagement-trained model.
It is good at finding hooks, complete arcs, and quotable moments — which
correlates with performance — but the score is a quality proxy, not a
virality prediction.
"""
from __future__ import annotations

import json
import re
import urllib.request

from . import config

RUBRIC = """Score each clip 0-100 as the sum of:
- hook (0-30): does the first 3 seconds create a curiosity gap, bold claim, or tension?
- emotion (0-25): stakes, conflict, humor, awe, outrage, or vulnerability
- completeness (0-20): self-contained arc — setup and payoff both inside the clip
- quotability (0-15): a line someone would screenshot, repeat, or argue with
- clarity (0-10): understandable with zero context about the full video"""

SYSTEM = f"""You are a short-form video editor who has cut thousands of clips \
for TikTok/Reels/Shorts. You receive a timestamped transcript and select the \
strongest self-contained moments.

{RUBRIC}

Hard rules:
- Each clip must be {{min_len}}-{{max_len}} seconds long.
- start must land at the beginning of a sentence; end at the end of one.
- Never cut mid-thought. A great line with no setup scores low on completeness.
- Prefer moments that work with NO context. Inside jokes and callbacks fail.
- Respond with ONLY a JSON array. No markdown fences, no preamble."""

PROMPT = """Video title: {title}
Channel: {channel}

Timestamped transcript (each line: [start_s - end_s] text):
{transcript_lines}

Select the {max_clips} strongest clips. Respond with ONLY a JSON array of objects:
[
  {{
    "start": <float seconds>,
    "end": <float seconds>,
    "title": "<punchy 6-10 word clip title>",
    "hook_line": "<the opening line of the clip, verbatim from transcript>",
    "scores": {{"hook": int, "emotion": int, "completeness": int, "quotability": int, "clarity": int}},
    "total": <int 0-100>,
    "rationale": "<one sentence: why this works>",
    "suggested_caption": "<platform caption, 1-2 lines>",
    "hashtags": ["<3-5 relevant hashtags without #>"]
  }}
]"""

CHUNK_SECONDS = 300  # 5-min windows keep prompts short enough for small local models
CHUNK_OVERLAP = 30


def _ollama_chat(system: str, user: str) -> str:
    payload = json.dumps({
        "model": config.OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": True,
    }).encode()
    req = urllib.request.Request(
        f"{config.OLLAMA_HOST}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    parts = []
    # timeout=None: no per-read deadline; streaming keeps the socket alive token-by-token
    with urllib.request.urlopen(req, timeout=None) as resp:
        for raw_line in resp:
            line = raw_line.strip()
            if not line:
                continue
            chunk = json.loads(line)
            parts.append(chunk["message"]["content"])
            if chunk.get("done"):
                break
    return "".join(parts)


def _transcript_lines(segments: list[dict], start: float | None = None, end: float | None = None) -> str:
    lines = []
    for seg in segments:
        if start is not None and seg["end"] < start:
            continue
        if end is not None and seg["start"] > end:
            continue
        lines.append(f"[{seg['start']:.1f} - {seg['end']:.1f}] {seg['text']}")
    return "\n".join(lines)


def _parse_json_array(text: str) -> list[dict]:
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    match = re.search(r"\[.*\]", text, flags=re.DOTALL)
    if not match:
        raise ValueError(f"No JSON array in model response:\n{text[:500]}")
    return json.loads(match.group(0))


def _snap_to_sentences(clip: dict, segments: list[dict]) -> dict:
    """Snap start/end to nearest transcript segment boundaries."""
    starts = [s["start"] for s in segments]
    ends = [s["end"] for s in segments]
    clip["start"] = min(starts, key=lambda t: abs(t - clip["start"]))
    clip["end"] = min(ends, key=lambda t: abs(t - clip["end"]))
    return clip


def find_moments(transcript: dict, video_meta: dict, max_clips: int = None) -> list[dict]:
    max_clips = max_clips or config.DEFAULT_MAX_CLIPS
    segments = transcript["segments"]
    if not segments:
        return []

    duration = segments[-1]["end"]

    # Build chunk windows
    windows = []
    t = 0.0
    while t < duration:
        windows.append((t, min(t + CHUNK_SECONDS, duration)))
        t += CHUNK_SECONDS - CHUNK_OVERLAP
    per_window = max_clips if len(windows) == 1 else max(3, max_clips // 2 + 1)

    candidates = []
    for (w_start, w_end) in windows:
        lines = _transcript_lines(segments, w_start, w_end)
        if not lines.strip():
            continue
        system = SYSTEM.format(min_len=int(config.MIN_CLIP_SECONDS), max_len=int(config.MAX_CLIP_SECONDS))
        user = PROMPT.format(
            title=video_meta.get("title", ""),
            channel=video_meta.get("channel", ""),
            transcript_lines=lines,
            max_clips=per_window,
        )
        try:
            text = _ollama_chat(system, user)
            candidates.extend(_parse_json_array(text))
        except (ValueError, json.JSONDecodeError) as e:
            print(f"  [warn] window {w_start:.0f}-{w_end:.0f}s: unparseable response ({e})")

    # Validate, snap, dedupe overlapping candidates (keep higher score)
    valid = []
    for c in candidates:
        try:
            length = float(c["end"]) - float(c["start"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (config.MIN_CLIP_SECONDS * 0.7 <= length <= config.MAX_CLIP_SECONDS * 1.3):
            continue
        valid.append(_snap_to_sentences(c, segments))

    valid.sort(key=lambda c: c.get("total", 0), reverse=True)
    chosen = []
    for c in valid:
        if any(_overlap(c, k) > 0.4 for k in chosen):
            continue
        chosen.append(c)
        if len(chosen) >= max_clips:
            break
    return chosen


def _overlap(a: dict, b: dict) -> float:
    inter = max(0.0, min(a["end"], b["end"]) - max(a["start"], b["start"]))
    shorter = min(a["end"] - a["start"], b["end"] - b["start"])
    return inter / shorter if shorter > 0 else 0.0
