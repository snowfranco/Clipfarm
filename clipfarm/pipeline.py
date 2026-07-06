"""Orchestrates the full pipeline:
download -> transcribe -> find moments -> per clip: cut, reframe, captions, render.
Writes clips + metadata.json to workspace/clips/<video_id>/.
"""
import json
import re

from . import config, download, transcribe, moments, reframe, captions, render


def _slug(text: str, n: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:n] or "clip"


def run(url: str, max_clips: int = None, skip_reframe: bool = False) -> dict:
    render.check_ffmpeg()
    config.ensure_dirs()

    print("[1/5] Downloading…")
    video = download.download(url)
    print(f"      {video['title']} ({video['duration']}s)")

    print("[2/5] Transcribing (cached after first run)…")
    transcript = transcribe.transcribe(video["video_path"], video["id"])
    n_words = sum(len(s["words"]) for s in transcript["segments"])
    print(f"      {len(transcript['segments'])} segments, {n_words} words")

    print(f"[3/5] Finding moments with {config.OLLAMA_MODEL}…")
    clips = moments.find_moments(transcript, video, max_clips=max_clips)
    if not clips:
        print("      No viable clips found.")
        return {"clips": []}
    for c in clips:
        print(f"      {c['total']:>3}  [{c['start']:.0f}s → {c['end']:.0f}s]  {c['title']}")

    out_dir = config.CLIPS_DIR / video["id"]
    out_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for i, clip in enumerate(clips, 1):
        name = f"{i:02d}-{_slug(clip['title'])}"
        print(f"[4/5] Rendering clip {i}/{len(clips)}: {clip['title']}")

        raw = out_dir / f"{name}.raw.mp4"
        render.cut_clip(video["video_path"], clip["start"], clip["end"], raw)

        if skip_reframe:
            framed = raw
        else:
            print("      face-tracked reframe to 9:16…")
            framed = out_dir / f"{name}.framed.mp4"
            reframe.reframe(raw, framed)

        print("      captions…")
        words = transcribe.words_in_range(transcript, clip["start"], clip["end"])
        ass_path = out_dir / f"{name}.ass"
        captions.write_ass(words, clip["start"], ass_path)

        final = out_dir / f"{name}.mp4"
        render.finalize(framed, raw, ass_path, final)

        # clean intermediates
        for p in {raw, framed} - {final}:
            p.unlink(missing_ok=True)
        clip["file"] = str(final)
        results.append(clip)

    meta_path = out_dir / "metadata.json"
    meta_path.write_text(json.dumps({"video": {k: v for k, v in video.items() if k != "video_path"},
                                     "clips": results}, indent=2, default=str))
    print(f"[5/5] Done. {len(results)} clips + metadata.json in {out_dir}")
    return {"clips": results, "out_dir": str(out_dir)}
