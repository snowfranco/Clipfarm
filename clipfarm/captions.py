"""Generate burned-in 'Opus Clip style' captions: word groups with the
active word highlighted, as an .ass subtitle file.

Mechanism: for each spoken word we emit one Dialogue event covering that
word's duration, rendering the full group with the current word in the
highlight color. libass handles the rest at render time.
"""
from pathlib import Path

from . import config

ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font},{size},{base},{base},{outline},&H64000000&,-1,0,0,0,100,100,0,0,1,6,2,2,60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _ts(seconds: float) -> str:
    seconds = max(0.0, seconds)
    h = int(seconds // 3600)
    m = int(seconds % 3600 // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _group_words(words: list[dict]) -> list[list[dict]]:
    groups, cur = [], []
    for w in words:
        if cur:
            gap = w["start"] - cur[-1]["end"]
            ends_clause = cur[-1]["word"].endswith((".", "!", "?", ","))
            if len(cur) >= config.CAPTION_MAX_WORDS_PER_GROUP or gap > config.CAPTION_MAX_GAP_SECONDS or ends_clause:
                groups.append(cur)
                cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    return groups


def _esc(text: str) -> str:
    return text.replace("{", "(").replace("}", ")").replace("\\", "/")


def write_ass(words: list[dict], clip_start: float, out_path: Path) -> Path:
    """words: word dicts with absolute timestamps; clip_start subtracted."""
    hi = config.CAPTION_HIGHLIGHT_COLOR
    base = config.CAPTION_BASE_COLOR
    lines = [ASS_HEADER.format(
        w=config.OUT_WIDTH,
        h=config.OUT_HEIGHT,
        font=config.CAPTION_FONT,
        size=config.CAPTION_FONT_SIZE,
        base=base,
        outline=config.CAPTION_OUTLINE_COLOR,
        margin_v=int(config.OUT_HEIGHT * 0.28),
    )]

    for group in _group_words(words):
        for i, w in enumerate(group):
            start = w["start"] - clip_start
            # hold the last word of a group until the group's audio ends
            end = (group[i + 1]["start"] if i + 1 < len(group) else group[-1]["end"]) - clip_start
            if end <= start:
                end = start + 0.08
            parts = []
            for j, gw in enumerate(group):
                token = _esc(gw["word"].upper())
                if j == i:
                    parts.append(f"{{\\c{hi}}}{token}{{\\c{base}}}")
                else:
                    parts.append(token)
            text = " ".join(parts)
            lines.append(f"Dialogue: 0,{_ts(start)},{_ts(end)},Cap,,0,0,0,,{text}")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path
