"""Reframe horizontal video to 9:16 with face-tracked crop.

MVP approach (single dominant face):
- MediaPipe face detection every N frames
- Track the largest face; EMA-smooth the crop center with a dead zone
- Snap (no glide) when the face jumps far — treats it as a scene cut
- Fall back to center crop when no face is found

Known limitation: this is face TRACKING, not active-speaker detection.
On multi-person podcast wides it follows the biggest face, not necessarily
the talker. Phase 2: audio-visual active speaker detection (TalkNet-style).
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from . import config


def _detect_face_centers(video_path: Path) -> tuple[list[float | None], dict]:
    """Returns per-frame face center x (source px, None = no detection) + video props."""
    import mediapipe as mp

    cap = cv2.VideoCapture(str(video_path))
    props = {
        "fps": cap.get(cv2.CAP_PROP_FPS) or config.OUT_FPS_FALLBACK,
        "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        "frames": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
    }

    centers: list[float | None] = []
    with mp.solutions.face_detection.FaceDetection(
        model_selection=1, min_detection_confidence=0.5
    ) as detector:
        idx = 0
        last = None
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if idx % config.FACE_DETECT_EVERY_N_FRAMES == 0:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                res = detector.process(rgb)
                if res.detections:
                    # largest face wins
                    best = max(
                        res.detections,
                        key=lambda d: d.location_data.relative_bounding_box.width
                        * d.location_data.relative_bounding_box.height,
                    )
                    bb = best.location_data.relative_bounding_box
                    last = (bb.xmin + bb.width / 2) * props["width"]
                else:
                    last = None
            centers.append(last)
            idx += 1
    cap.release()
    return centers, props


def _smooth_crop_xs(centers: list[float | None], props: dict, crop_w: int) -> np.ndarray:
    """EMA-smoothed left-edge x of the crop window per frame."""
    w = props["width"]
    default = w / 2
    half = crop_w / 2
    dead = config.CROP_DEAD_ZONE_FRAC * w
    snap = config.CROP_SNAP_THRESHOLD_FRAC * w
    alpha = config.CROP_SMOOTHING_ALPHA

    smoothed = np.zeros(len(centers))
    cur = next((c for c in centers if c is not None), default)
    for i, c in enumerate(centers):
        target = c if c is not None else cur
        delta = target - cur
        if abs(delta) > snap:
            cur = target            # scene cut: snap
        elif abs(delta) > dead:
            cur += alpha * delta    # glide
        smoothed[i] = min(max(cur - half, 0), w - crop_w)
    return smoothed


def reframe(clip_path: Path, out_path: Path) -> Path:
    """Write a 9:16 face-tracked video (no audio) to out_path."""
    centers, props = _detect_face_centers(clip_path)
    src_h, src_w = props["height"], props["width"]

    crop_w = int(src_h * 9 / 16)
    if crop_w >= src_w:  # source already narrow — pad instead of crop
        crop_w = src_w
    crop_xs = _smooth_crop_xs(centers, props, crop_w)

    cap = cv2.VideoCapture(str(clip_path))
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(
        str(out_path), fourcc, props["fps"], (config.OUT_WIDTH, config.OUT_HEIGHT)
    )

    i = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        x = int(crop_xs[min(i, len(crop_xs) - 1)])
        cropped = frame[:, x : x + crop_w]
        resized = cv2.resize(cropped, (config.OUT_WIDTH, config.OUT_HEIGHT), interpolation=cv2.INTER_LANCZOS4)
        writer.write(resized)
        i += 1

    cap.release()
    writer.release()
    return out_path
