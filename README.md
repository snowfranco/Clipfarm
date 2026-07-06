# clipfarm

YouTube link → AI-selected moments → 9:16 face-tracked reframe → burned-in karaoke captions → scored clips ready for Shorts/Reels/TikTok. Local-first, Python, no SaaS.

## Pipeline

```
yt-dlp ──► faster-whisper ──► Claude (moment selection ──► ffmpeg cut ──► MediaPipe ──► ASS captions ──► ffmpeg
download    word timestamps     + virality rubric)          frame-accurate  face-track     karaoke style    final render
```

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
brew install ffmpeg            # or apt install ffmpeg
cp .env.example .env           # add your ANTHROPIC_API_KEY
export $(cat .env | xargs)
```

Python 3.10–3.12 recommended (mediapipe wheel availability). Whisper `small` is the speed/quality sweet spot on CPU; use `large-v3` + CUDA if you have a GPU.

## Run

```bash
python -m clipfarm "https://youtube.com/watch?v=..."
python -m clipfarm "https://..." --max-clips 3 --skip-reframe
```

Output lands in `workspace/clips/<video_id>/`: final `NN-title.mp4` files (1080×1920, h264/aac, faststart) plus `metadata.json` with per-clip scores, suggested captions, and hashtags.

Upload a finished clip to YouTube Shorts (needs `client_secret.json`, see below):

```bash
python -m clipfarm upload workspace/clips/abc123/01-the-hook.mp4 \
  --title "Why nobody tells you this" --tags "ai,productivity" --privacy private
```

## How the "virality score" actually works

It's a Claude rubric, not an engagement-trained model: hook (30) + emotion (25) + completeness (20) + quotability (15) + clarity (10). It reliably finds self-contained moments with strong openings — which correlates with performance — but treat it as clip *quality*, not a prediction. If you later collect your own posting data (views per clip vs. score), you can calibrate or replace it. That feedback loop is the real moat Opus Clip claims to have.

## Known limitations (deliberate MVP cuts)

**Speaker tracking** is face tracking: MediaPipe follows the largest face with a smoothed crop (dead zone + snap-on-scene-cut). On single-speaker / talking-head / podcast-closeup content this looks right. On multi-person wide shots it follows the biggest face, not the active speaker. True active-speaker detection (TalkNet-class audio-visual models) is phase 3 — it's a meaningful engineering lift.

**Direct export** ships YouTube-only:

| Platform | Status | Why |
|---|---|---|
| YouTube Shorts | ✅ works (OAuth desktop flow, uploads private by default) | Data API v3, no app review for personal use |
| TikTok | ❌ phase 2 | Content Posting API requires app audit/approval |
| Instagram Reels | ❌ phase 2 | Graph API requires Business/Creator account + app review |

For TikTok/IG meanwhile: the rendered files are already spec-correct, and `metadata.json` has the caption + hashtags to paste.

**Reframing** re-encodes via OpenCV frame-by-frame — correct but not fast (~0.5–2× realtime on CPU per clip). Fine for 5 clips; batch jobs would want the crop timeline fed to ffmpeg instead.

## YouTube upload setup

1. Google Cloud Console → new project → enable **YouTube Data API v3**
2. OAuth consent screen (External, add yourself as test user)
3. Credentials → OAuth client ID → **Desktop app** → download as `client_secret.json` in project root
4. First `upload` run opens a browser for consent; token cached to `yt_token.json`

## Roadmap

1. **Now**: validate moment selection quality on real videos; tune the rubric prompt against your own taste
2. **Phase 2**: TikTok/IG API onboarding; caption style presets; b-roll/emoji emphasis; auto-hook text overlay on first 2s
3. **Phase 3**: active speaker detection for multi-person content; engagement feedback loop to calibrate scores; web UI

## Cost ballpark

Per 1-hour video: Whisper is free (local), Claude moment selection ≈ 15–25k input tokens per 15-min window (~$0.05–0.15/video on Sonnet). The expensive part is your CPU time, not API spend.
