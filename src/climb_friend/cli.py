"""`climb-friend analyze <video>` command."""

import argparse
import sys

from .params import Params
from .pipeline import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="climb-friend")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("analyze", help="Analyze a climbing video")
    p.add_argument("video", help="Path to the input video file")
    p.add_argument("-o", "--out", default="out", help="Output directory")
    p.add_argument("--fps", type=float, default=30.0, help="Target frame rate")

    pv = sub.add_parser("view", help="Open the interactive viewer for an output folder")
    pv.add_argument("dir", help="Analysis output folder (contains analysis.json + video.mp4)")
    pv.add_argument("--port", type=int, default=8000)
    pv.add_argument("--no-open", action="store_true", help="Do not open a browser")

    args = parser.parse_args(argv)

    if args.command == "analyze":
        import os

        if not os.path.isfile(args.video):
            print(f"error: input not found: {args.video}", file=sys.stderr)
            return 2
        analysis = run(args.video, args.out, Params(), fps=args.fps)
        active = sum(1 for f in analysis.frames if f.active)
        print(
            f"Wrote {args.out}/analysis.json "
            f"({len(analysis.frames)} frames, {active} in climb window)"
        )
        return 0

    if args.command == "view":
        import os

        from .serve import serve

        dist = os.path.join(os.path.dirname(__file__), "..", "..", "viewer", "dist")
        if not os.path.isdir(args.dir):
            print(f"error: not a directory: {args.dir}", file=sys.stderr)
            return 2
        serve(args.dir, os.path.abspath(dist), port=args.port, open_browser=not args.no_open)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
