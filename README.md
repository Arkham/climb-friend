# climb-friend

Balance-coaching overlay for climbing videos. Feed it a head-on clip of a climb
and it estimates your pose per frame, computes your center of gravity (COG),
infers which limbs are planted, and scores how balanced you are — a moving COG
marker plus a green / yellow / red verdict you can scrub through in an
interactive viewer and export as an annotated video.

The goal is pedagogical: seeing *when* and *why* your weight is off your base of
support helps you climb more efficiently.

![The climb-friend viewer: pose skeleton, center-of-gravity line, and per-frame balance verdict alongside climb stats and controls](images/demo.webp)

See [`docs/superpowers/specs/2026-07-03-climb-friend-design.md`](docs/superpowers/specs/2026-07-03-climb-friend-design.md)
for the full design.

## How it works

```
your clip (.mov/.mp4)
      │
      ▼  climb-friend analyze
  out/analysis.json  +  out/video.mp4      (analyze once — heavy CV)
      │
      ▼  climb-friend view
  browser viewer: scrub · timeline · stats · export   (render many)
```

- **`analyze`** (Python) is the heavy computer-vision pass: transcode →
  MediaPipe pose → COG → floor/climb-window → contacts → balance → smoothing.
  It writes `analysis.json` (the shared contract) and a web-playable `video.mp4`.
- **viewer** (TypeScript) plays the video with the overlay drawn live and lets
  you scrub, tweak thresholds, trim the climb window, and export.

## Requirements

- Python 3.11–3.13, managed with [`uv`](https://docs.astral.sh/uv/)
- [`ffmpeg`](https://ffmpeg.org/) + `ffprobe` on your `PATH`
- Node 18+ and [`pnpm`](https://pnpm.io/) 9 (for the viewer)
- `curl` or `wget` (to download the pose model)

## Setup

```bash
# 1. Python deps
uv sync

# 2. Pose model (~30MB, not checked into git)
./scripts/fetch_model.sh

# 3. Viewer
pnpm --dir viewer install
pnpm --dir viewer build
```

## Usage

Record a head-on clip of a single climber (`.mov` or `.mp4` — see
[Scope](#scope-v1)), then analyze it:

```bash
uv run climb-friend analyze path/to/climb.mov -o out
```

`analyze` is the heavy computer-vision pass (a ~20s clip takes ~30–60s) and
writes `out/analysis.json` + `out/video.mp4`. Open the interactive viewer for
the result:

```bash
uv run climb-friend view out          # opens your browser at 127.0.0.1:8000
```

Then use the viewer to scrub, adjust the climb-window trim handles and balance
thresholds (re-colors instantly, no re-analysis), toggle overlays, and export an
annotated video. Pass `--port N` to change the port, or `--no-open` to skip
opening the browser.

## Development

`make check` runs the same non-mutating suite as CI for both Python and the
viewer:

```bash
make check     # lint + format-check + typecheck + tests (Python + viewer)
make format    # auto-fix formatting + lint (ruff + prettier)
make test      # just the unit tests (pytest + vitest)
```

The end-to-end tests drive the real viewer with Playwright against a generated
fixture. Install the browser once, then run `make e2e` (it builds the fixture
for you):

```bash
pnpm --dir viewer exec playwright install chromium   # one-time
make e2e
```

Or per-language:

```bash
uv run pytest                         # Python tests
uv run ruff check . && uv run mypy    # Python lint + typecheck
pnpm --dir viewer test                # viewer unit tests (vitest)
pnpm --dir viewer exec tsc --noEmit   # viewer typecheck
pnpm --dir viewer format:check        # viewer formatting (prettier)
```

## Scope (v1)

Single climber, roughly static camera, filmed head-on, full body mostly visible.
Balance is 2D (left/right, up/down as seen by the camera). Out of scope for v1:
hold detection, 3D/depth balance, multi-person, handheld footage, real-time. See
the design doc for the full list.
