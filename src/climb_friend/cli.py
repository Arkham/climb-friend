"""`climb-friend analyze <video>` and `climb-friend view <dir>` commands."""

import argparse
import os
import sys

from .params import Params
from .pipeline import run
from .video import VideoError


def _viewer_dist() -> str | None:
    """Locate the built viewer, tolerating both source checkouts and installs.

    Order: `CLIMB_FRIEND_VIEWER_DIST` env override, then a few known layouts.
    """
    env = os.environ.get("CLIMB_FRIEND_VIEWER_DIST")
    candidates = [env] if env else []
    here = os.path.dirname(__file__)
    candidates += [
        os.path.join(here, "..", "..", "viewer", "dist"),  # source checkout
        os.path.join(here, "viewer_dist"),  # bundled into the package
        os.path.join(sys.prefix, "share", "climb-friend", "viewer", "dist"),
    ]
    for c in candidates:
        if c and os.path.isfile(os.path.join(c, "index.html")):
            return os.path.abspath(c)
    return None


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
        if not os.path.isfile(args.video):
            print(f"error: input not found: {args.video}", file=sys.stderr)
            return 2
        try:
            analysis = run(args.video, args.out, Params(), fps=args.fps, progress=True)
        except (VideoError, FileNotFoundError) as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
        active = sum(1 for f in analysis.frames if f.active)
        print(
            f"Wrote {args.out}/analysis.json "
            f"({len(analysis.frames)} frames, {active} in climb window)"
        )
        return 0

    if args.command == "view":
        from .serve import serve

        if not os.path.isdir(args.dir):
            print(f"error: not a directory: {args.dir}", file=sys.stderr)
            return 2
        dist = _viewer_dist()
        if dist is None:
            print(
                "error: viewer not built. Run: pnpm --dir viewer install && "
                "pnpm --dir viewer build",
                file=sys.stderr,
            )
            return 2
        serve(args.dir, dist, port=args.port, open_browser=not args.no_open)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
