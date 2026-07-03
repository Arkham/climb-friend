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
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
