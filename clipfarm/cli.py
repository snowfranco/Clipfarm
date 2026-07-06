"""CLI.

  python -m clipfarm <youtube_url> [--max-clips 5] [--skip-reframe]
  python -m clipfarm upload <clip.mp4> --title "..." [--privacy private]
"""
import argparse
import json
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(prog="clipfarm", description="YouTube → viral 9:16 clips with captions")
    sub = parser.add_subparsers(dest="cmd")

    p_run = sub.add_parser("run", help="full pipeline")
    p_run.add_argument("url")
    p_run.add_argument("--max-clips", type=int, default=None)
    p_run.add_argument("--skip-reframe", action="store_true", help="keep original framing (faster)")

    p_up = sub.add_parser("upload", help="upload a finished clip to YouTube Shorts")
    p_up.add_argument("file")
    p_up.add_argument("--title", required=True)
    p_up.add_argument("--description", default="")
    p_up.add_argument("--tags", default="", help="comma-separated")
    p_up.add_argument("--privacy", default="private", choices=["private", "unlisted", "public"])

    # allow `python -m clipfarm <url>` shorthand
    argv = sys.argv[1:]
    if argv and argv[0] not in ("run", "upload", "-h", "--help"):
        argv = ["run"] + argv
    args = parser.parse_args(argv)

    if args.cmd == "run":
        from . import pipeline
        result = pipeline.run(args.url, max_clips=args.max_clips, skip_reframe=args.skip_reframe)
        if result["clips"]:
            print("\nVirality scores:")
            for c in sorted(result["clips"], key=lambda c: c["total"], reverse=True):
                print(f"  {c['total']:>3}  {c['title']}")
                print(f"       hook {c['scores']['hook']}/30 · emotion {c['scores']['emotion']}/25 · "
                      f"complete {c['scores']['completeness']}/20 · quote {c['scores']['quotability']}/15 · "
                      f"clarity {c['scores']['clarity']}/10")
    elif args.cmd == "upload":
        from . import export_youtube
        url = export_youtube.upload_short(
            Path(args.file), args.title, args.description,
            [t.strip() for t in args.tags.split(",") if t.strip()],
            privacy=args.privacy,
        )
        print(f"Uploaded: {url}")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
