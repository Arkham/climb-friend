# climb-friend — Design

**Date:** 2026-07-03
**Status:** Approved (pending spec review + implementation plan)

## 1. Summary

**climb-friend** is a local tool that turns a head-on climbing video into a
balance-coaching overlay. You feed it a video clip you recorded (e.g. on an
iPhone); it estimates your full-body pose per frame, computes your center of
gravity (COG), infers which limbs are planted on the wall, and scores how
balanced you are. The result is a moving COG marker plus a green / yellow / red
balance state that you can watch back, scrub through in an interactive viewer,
and export as an annotated video.

The goal is pedagogical: seeing *when* and *why* your weight is off your base of
support helps you climb more efficiently.

## 2. Scope

### In scope for v1
- Single climber in frame.
- Roughly static camera (tripod / propped on the ground).
- Full body visible for most of the climb.
- Filmed roughly head-on to the wall.
- **2D (in-plane) balance** — left/right and up/down, as seen by the camera.
- **Motion-based contact detection** (which limbs are planted vs in transit).
- **Automatic climb-window detection** — analyze only the active climb (from
  when the climber leaves the floor to when they get back off), detected via a
  floor line, with manual trim handles to correct it.
- **Interactive viewer** + **annotated video export**.
- **Input = any local video file**, format-agnostic (handled by `ffmpeg`).

### Explicitly out of scope for v1
- Hold detection / recognizing specific holds on the wall.
- Depth / 3D balance (how far the hips are off the wall).
- Multi-person analysis (a passer-by may cause a brief blip; we track the
  most prominent person).
- Handheld / panning footage; climbing out of frame on tall walls.
- Training a custom pose model (we use a strong pretrained model).
- Real-time / live processing.
- Fetching video directly from a URL (e.g. an Instagram link). Deferred; a
  downloaded file works today, and a `yt-dlp`-based fetch could be added later.

### Definition of "balanced"
We use a **base-of-support** model (feet-centric): drop a vertical gravity line
from the COG; balanced when it lands within the horizontal span of the planted
feet. The underlying number is the **horizontal offset** from the gravity line
to the nearest edge of that span (0 when inside), normalized by body scale. Two
thresholds map the offset to green / yellow / red.

### v1 "done" criteria
On a typical head-on bouldering clip:
- only the active climb is analyzed (idle time at the start/end is excluded);
- the COG marker visibly tracks the body sensibly;
- the base of support responds when a foot is lifted;
- the green / yellow / red verdict broadly matches what the climber would judge
  by eye;
- the clip can be scrubbed in the viewer and exported to an annotated video.

## 3. Architecture

Three thin pieces around one shared data file. Core principle:
**analyze once (heavy CV), render many (viewer + export), with the overlay
defined in exactly one place.**

```
iPhone/other clip (.mov/.mp4/…)
        │
        ▼
┌──────────────────────────────────────────────────────────┐
│ ① analyze  — Python CLI (heavy, runs once)                 │
│   transcode → mp4 (H.264) · MediaPipe pose (33 landmarks)  │
│   center of gravity (segment masses) · floor + climb window│
│   contact detection · base of support + balance score      │
│   temporal smoothing                                       │
└──────────────────────────────────────────────────────────┘
        │ writes
        ▼
   analysis.json  (the shared contract)      +   video.mp4 (web-playable)
        │
        ├──────────────────────────┬───────────────────────────┐
        ▼                          ▼                            │
┌───────────────────┐   ┌───────────────────────┐   ┌──────────────────────┐
│ ② viewer (browser)│   │ ③ export (same         │   │ shared overlay        │
│ <video>+<canvas>  │   │ canvas renderer → file)│   │ renderer — one module │
│ scrub · timeline  │   │ annotated .mp4         │   │ used by ② and ③       │
│ · stats           │   │                        │   │ (skeleton, COG, base, │
└───────────────────┘   └───────────────────────┘   │  color) defined once  │
                                                     └──────────────────────┘
```

### Components
- **`analyze` (Python CLI):** the heavy computer-vision pipeline. Reads a video
  file, writes `analysis.json` and a web-playable `video.mp4` into an output
  folder. Runs once per clip.
- **`analysis.json` (shared contract):** compact per-frame data — landmarks,
  COG, planted state, base-of-support span, balance offset + state, confidence,
  plus video metadata and the parameters used.
- **Shared overlay renderer (browser, one module):** a pure function of
  `(frameData, canvas)` that draws the skeleton, COG dot + gravity line, planted
  / in-transit markers, base-of-support bar, and balance-colored border. Used by
  both the viewer and export so they stay pixel-identical.
- **`view` (viewer):** a small local web app that plays `video.mp4` with the
  overlay drawn live, offering scrub, a balance timeline, stats, and overlay
  toggles.
- **`export`:** a button in the viewer that drives the same renderer to encode
  an annotated video file.

### Language / stack rationale
- **Python** for `analyze` — best computer-vision ecosystem (MediaPipe,
  OpenCV, ffmpeg bindings). Managed with `uv`.
- **Browser (TypeScript/JS)** for viewer + export — interactive scrubbing,
  canvas overlays, and timeline UI are near-free in the browser and far cleaner
  than a desktop GUI.
- **MediaPipe Pose** as the initial pose model (33 landmarks including explicit
  hand/foot points; runs well on the target Mac). Wrapped behind an interface so
  it can be swapped later.

## 4. The analysis pipeline

`analyze` runs these stages per video, all writing into `analysis.json`. Each
stage is an independently testable unit with a clear input → output.

1. **Normalize the input.** `ffmpeg` transcodes to H.264 mp4, applies correct
   rotation (iPhone videos carry orientation metadata), and produces a known
   constant frame rate. All downstream work happens in this normalized space.
2. **Pose estimation.** Run MediaPipe Pose per frame → 33 landmarks (nose,
   shoulders, elbows, wrists + hand points, hips, knees, ankles + heel/foot
   points), each with a visibility score. Landmarks are in normalized image
   coordinates (0–1), so the math is resolution-independent.
3. **Center of gravity.** Compute COG as the mass-weighted average of body
   segments using standard anthropometric data (Dempster/Winter segment mass
   fractions and each segment's center-of-mass position along its length). The
   landmark-to-segment mapping below is **fixed** so the calculation is
   deterministic across implementations. Output: one COG point per frame in
   normalized coordinates. (2D: the z/depth axis is ignored for v1.)

   | Segment (×2 = per side) | Proximal → distal landmark | Mass frac. | COM (from proximal) |
   |---|---|---|---|
   | Head | midpoint(left_ear 7, right_ear 8) — point mass | 0.081 | — |
   | Trunk | midpoint(shoulders 11,12) → midpoint(hips 23,24) | 0.497 | 0.50 |
   | Upper arm ×2 | shoulder (11/12) → elbow (13/14) | 0.028 | 0.436 |
   | Forearm ×2 | elbow (13/14) → wrist (15/16) | 0.016 | 0.430 |
   | Hand ×2 | wrist (15/16) → index (19/20) | 0.006 | 0.506 |
   | Thigh ×2 | hip (23/24) → knee (25/26) | 0.100 | 0.433 |
   | Shank ×2 | knee (25/26) → ankle (27/28) | 0.0465 | 0.433 |
   | Foot ×2 | heel (29/30) → foot_index (31/32) | 0.0145 | 0.50 |

   Fractions sum to 1.0. Numbers are the checked-in constants; a future model
   swap must supply its own equivalent table.
4. **Climb-window detection (floor-based).** Estimate the floor line as the
   stable resting foot/ankle height during the still, low-motion frames at the
   start (in image coordinates, y grows downward, so the floor is near the
   maximum foot-y while standing). The climb **starts** when both feet rise
   above the floor by a body-scale margin and stay up (hysteresis + minimum
   duration guard against fidgets); it **ends** when the feet return to the floor
   line and settle (or the climber lands after dropping off). A mid-route rest
   does not end the climb — the feet are still off the floor. Fallback: if no
   floor / standing period is detectable (e.g. floor framed out of view), the
   whole clip is treated as active and the user trims manually. Output: a floor
   line, a suggested `climb_window`, and a per-frame `active` flag.
5. **Contact detection (motion-based).** For each hand and foot, track its
   speed frame-to-frame on the **smoothed** positions (raw keypoint jitter is
   too noisy — real planted feet never register), normalized by body scale
   (shoulder-to-hip distance) so it is zoom-independent. Below a threshold for a
   short window → **planted**; above → **in transit**. Hysteresis prevents
   flicker. The threshold is the exposed sensitivity knob; its default
   (`0.3` body-scale/s) was calibrated against real bouldering footage — an
   early `0.02` guess left every foot reading as in-transit.
6. **Base of support + balance score.** The base is the horizontal span between
   planted feet (a single planted foot → the base is essentially a point; both
   feet in transit → no base). The raw balance number is the horizontal distance
   from the COG to the nearest edge of that span (0 when inside), normalized by
   body scale. Two thresholds map it to green / yellow / red. When the base has
   collapsed, the same offset reads as more severe — the desired coaching
   signal.
7. **Smoothing & confidence.** Landmarks and COG get light temporal smoothing (a
   One-Euro filter, params in `params.smoothing`) so the dot and colors do not
   jitter. The balance `offset` is derived directly from the smoothed COG + base
   each frame (NOT separately smoothed): the base geometry changes discretely
   when a foot plants/lifts, so a lagging filter would report an offset
   inconsistent with the base the overlay draws. **`analysis.json` stores the
   smoothed values**
   — the renderer therefore stays a pure, stateless function of a single frame's
   data (critical for the shared viewer/export renderer). Raw landmarks are not
   persisted. Per-frame `confidence` is the **mean MediaPipe visibility of the 8
   key joints** (shoulders 11/12, hips 23/24, knees 25/26, ankles 27/28); a
   frame with `confidence < params.confidence_threshold` is marked
   `low_confidence` and shown neutral.

## 5. Shared data contract (`analysis.json`)

All coordinates are normalized to 0–1 (resolution-independent). The viewer and
export scale by the video's width/height.

```jsonc
{
  "version": 1,
  "video": { "path": "video.mp4", "width": 1080, "height": 1920,
             "fps": 30, "frame_count": 900, "duration_s": 30 },
  "params": {                        // every knob used, for reproducibility
    "pose_model": "mediapipe_pose_heavy",
    "contact_speed_threshold": 0.3,    // body-scale units/s (calibrated on real footage)
    "contact_hysteresis_s": 0.15,
    "balance_thresholds": { "yellow": 0.15, "red": 0.35 },
    "confidence_threshold": 0.6,       // below → frame marked low_confidence
    "floor": { "margin": 0.05, "min_climb_s": 1.0, "hysteresis_s": 0.3 },
    "smoothing": { "min_cutoff": 1.0, "beta": 0.007, "d_cutoff": 1.0 }
  },
  "floor": { "y": 0.91, "auto": true },          // detected floor line
  "climb_window": { "start_t": 3.4, "end_t": 27.1, "auto": true },
  "frames": [
    {
      "i": 150, "t": 5.0, "confidence": 0.94, "active": true,   // mid-climb
      "landmarks": [ { "name": "left_shoulder", "x": 0.51, "y": 0.32, "v": 0.98 } /* …33 */ ],
      "cog": { "x": 0.50, "y": 0.55 },
      "contacts": {
        "left_foot":  { "planted": true,  "x": 0.42, "y": 0.88 },
        "right_foot": { "planted": false, "x": 0.61, "y": 0.79 },
        "left_hand":  { "planted": true,  "x": 0.47, "y": 0.20 },
        "right_hand": { "planted": true,  "x": 0.55, "y": 0.18 }
      },
      "base_of_support": { "x_min": 0.42, "x_max": 0.42, "kind": "one_foot" },
      "balance": { "offset": 0.28, "state": "yellow" }
    }
    // …one entry per frame
  ]
}
```

Notes:
**Definitive per-frame rules (schema-validated, no ambiguity):**
- `no_pose` frame: `landmarks: []`, `contacts: null`, `cog: null`,
  `base_of_support: null`, `balance: { "state": "no_pose", "offset": null }`.
- `low_confidence` frame: `landmarks`/`cog` are still populated (best estimate),
  `balance: { "state": "low_confidence", "offset": null }`.
- `dynamic` frame (both feet in transit, `base_of_support.kind: "none"`):
  `balance: { "state": "dynamic", "offset": null }`.
- `idle` frame (outside `climb_window`): `active: false`,
  `balance: { "state": "idle", "offset": null }`. Pose/COG may still be present.
- `offset` is a real number **only** for `green` / `yellow` / `red` frames.
  Because the threshold sliders re-color from `offset`, they only ever affect
  those frames; `null`-offset states are never re-colored (correct behavior).
- `floor.y` is the detected floor line (normalized); `climb_window` is the
  suggested active span; each frame carries an `active` flag. Idle frames are
  excluded from stats.
- `base_of_support.kind` is one of `two_feet` | `one_foot` | `none`.
- `balance.state` is one of `green` | `yellow` | `red` | `dynamic` (no base) |
  `idle` (outside climb window) | `no_pose` | `low_confidence`.
- A ~30s/30fps clip is ~900 frames — a few MB of JSON, fine for v1. Can be
  compacted later if needed.
- Because the raw `offset` is stored, the green/yellow/red thresholds are a pure
  mapping the viewer can re-apply instantly (threshold sliders re-color without
  re-analysis). Changing *contact sensitivity* requires a Python re-run.

## 6. Viewer & export

### Viewer
- A `view` command starts a small local server pointing at an output folder and
  opens the browser.
- The page loads `video.mp4` into an HTML5 `<video>` with a `<canvas>` layered
  exactly on top. As the video plays or is scrubbed, it selects the nearest
  analysis frame by timestamp and draws the overlay via the shared renderer:
  skeleton, COG dot + dashed gravity line, planted markers (solid green),
  in-transit markers (dashed yellow), base-of-support bar, and a border/badge
  colored by balance. The border/COG color is a **continuous green→yellow→red
  gradient** interpolated from the (smoothed) `offset` rather than snapping at the
  thresholds, so the color glides as balance changes; the badge still shows the
  discrete state label. The color is a pure function of `offset` + thresholds, so
  the viewer and export stay identical.
- **Climb-window trim handles:** two draggable handles preset to the
  auto-detected `climb_window`; the balance timeline spans only the climb, and
  idle frames are shown greyed. Adjusting the handles re-scopes stats/timeline
  instantly (client-side; no re-analysis).
- **Balance timeline strip:** the climb as a smooth green→yellow→red gradient
  (per-frame blended color), click to jump.
- **Sidebar:** time-in-each-state percentages, coaching flags (e.g. "base
  collapsed while reaching ×4", longest imbalance, low-confidence %), and
  overlay toggles. Stats are computed only over the active climb window.
- **Threshold sliders** re-color the timeline and overlay instantly from the
  stored `offset` (no re-analysis).

### Export
- An "Export annotated video" button drives the exact same (stateless) canvas
  renderer, stepping through frames, drawing the overlay onto an
  **`OffscreenCanvas` inside a Web Worker**, and encoding with WebCodecs
  `VideoEncoder`. Running off the main thread keeps the UI/progress bar
  responsive during export. Muxed to mp4 with a small muxer library
  (e.g. `mp4-muxer`).
- **Audio (v1 decision):** the primary WebCodecs path exports **video-only**
  (audio deferred), because reliable in-browser audio demux/mux is
  disproportionate work for a coaching tool with no meaningful audio. The
  **fallback** path (`MediaRecorder` on a `captureStream`, → webm) *does* carry
  audio but encodes in **real time** (a 30s clip takes ~30s) and is only used if
  WebCodecs/mp4 is unavailable. A clear message is shown if both fail.
- Export shares the renderer with the viewer; we never add a second (Python)
  drawing path.

## 7. Error handling & edge cases

- **No person / climber leaves frame** → frame marked `no_pose`; neutral "not
  tracking" overlay; balance `null`. Playback/export continue across the gap.
- **Occluded / low-visibility landmarks** → use MediaPipe visibility scores; if
  key joints are too uncertain, mark the frame low-confidence and draw neutral
  rather than a bogus verdict.
- **No planted feet** (dynamic move, both feet moving) → base undefined; show an
  explicit "dynamic / no base" state and flag it, never a fake green.
- **Floor not detectable** (framed out of view, no standing period) → fall back
  to treating the whole clip as active and rely on manual trim handles. A
  mid-route rest (feet still off the floor) must not be mistaken for the end of
  the climb.
- **Multiple people** → track the largest, most-central person; document the
  limitation.
- **Video problems** → corrupt/unreadable files produce a clear `analyze` error;
  odd codecs, variable frame rate, and rotation metadata are normalized by the
  `ffmpeg` step. Frames are streamed, not all held in memory; long clips just
  take longer, with a progress bar.
- **Export unsupported in the browser** → fall back to webm; worst case a clear
  message. Never a silent failure.

## 8. Testing strategy

The analysis/presentation split exists partly to make this testable.

- **Pure-function unit tests (Python):** COG from synthetic landmarks with known
  masses → known point; contact detection from synthetic keypoint trajectories →
  correct planted/in-transit with hysteresis; floor detection and climb-window
  segmentation from synthetic foot-height trajectories (including mid-route rest
  and no-floor fallback); balance scoring including behavior exactly at the
  yellow/red thresholds; the smoothing filter's response.
- **Schema/contract validation:** `analysis.json` validated against a schema so
  the viewer and export can trust it and format drift is caught.
- **Golden-fixture test:** one or two tiny checked-in clips → run `analyze` →
  assert the output matches a saved snapshot within tolerance. Catches pipeline
  regressions.
- **Renderer tests (JS):** the overlay renderer is a pure, stateless function of
  `(frameData, ctx)`. Unit-test the offset→color mapping and marker geometry
  directly in **vitest**. For pixel-level regression, render the same draw
  module to a Cairo-backed **`node-canvas`** context (the 2D API matches
  `OffscreenCanvas`) and snapshot the buffer — no headless browser needed for
  this layer. This guarantees viewer and export stay identical.
- **Export smoke test:** a **Playwright** headless-Chromium test drives the real
  WebCodecs/Worker path on a known `analysis.json` + tiny video and asserts the
  output file has the expected duration/frame count. (This is the only test that
  needs a real browser.)
- **Manual acceptance:** run on a few real clips against the §2 "done" criteria.

## 9. Open questions / future work

- Optional URL ingestion (e.g. `yt-dlp`) so an Instagram/YouTube link can be
  fetched to a file automatically.
- Depth / 3D balance ("hips too far off the wall") once a reliable single-view
  depth estimate is feasible.
- Hold detection to attribute limbs to specific holds.
- Multi-angle or multi-person support.
- Compacting `analysis.json` (e.g. columnar/binary) for very long clips.
- Carrying the original audio into the mp4 export (video-only in v1).
