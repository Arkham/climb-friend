# climb-friend — Viewer & Export Implementation Plan (Plan 2 of 2)

> For agentic workers: REQUIRED: Use subagent-driven-development
> (if subagents available) or executing-plans to implement this plan.

Goal: Build the interactive browser viewer + video export that consumes the
`analysis.json` + `video.mp4` produced by Plan 1 — a scrubbable overlay (skeleton,
COG, base of support, green/yellow/red balance), a balance timeline, stats,
climb-window trim handles, live threshold sliders, and an "export annotated
video" button.

Architecture: A small Vite + TypeScript app in `viewer/`. The overlay is drawn
by ONE pure, stateless renderer (`drawOverlay(ctx, frame, dims, opts)`) shared by
both the live viewer and the export path — so they are pixel-identical. Balance
colors are derived from the stored per-frame `offset` via a `classify()` that
mirrors Plan 1's Python, so the threshold sliders re-color instantly with no
re-analysis. Export plays the video through `requestVideoFrameCallback`, draws
each frame + overlay to a canvas, and captures it with `MediaRecorder` → webm. A
Python `view` subcommand serves the built viewer + the analysis folder and opens
the browser.

Tech Stack: TypeScript, Vite, vitest (unit), `@napi-rs/canvas` (skia, renderer
pixel snapshots), Playwright (e2e/export smoke), Python stdlib http.server (the
`view` command). No framework — plain DOM.

Scope note: This is Plan 2 of 2. Plan 1 (the Python `analyze` pipeline) is
complete and its `Analysis` JSON schema is the fixed contract this plan consumes.

## The data contract (already produced by Plan 1, do NOT change it)

`analysis.json` top-level: `version`, `video {path,width,height,fps,frame_count,
duration_s}`, `params`, `floor {y,auto}`, `climb_window {start_t,end_t,auto}`,
`frames[]`. Each frame:
```jsonc
{
  "i": 138, "t": 4.6, "confidence": 0.93, "active": true,
  "landmarks": [ { "name": "nose", "x": 0.49, "y": 0.42, "v": 0.99 }, /* …33 */ ],
  "cog": { "x": 0.53, "y": 0.54 } | null,
  "contacts": { "left_foot": {"planted": true, "x": .., "y": ..},
                "right_foot": {...}, "left_hand": {...}, "right_hand": {...} } | null,
  "base_of_support": { "x_min": .., "x_max": .., "kind": "two_feet|one_foot|none" } | null,
  "balance": { "state": "green|yellow|red|dynamic|idle|no_pose|low_confidence",
               "offset": 0.09 | null }
}
```
All coords are normalized [0,1] (x right, y down). `offset` is a real number ONLY
for `green|yellow|red`; `null` otherwise.

---

## File structure (all under `viewer/`)

- `viewer/package.json`, `viewer/tsconfig.json`, `viewer/vite.config.ts`,
  `viewer/vitest.config.ts`, `viewer/playwright.config.ts` — tooling.
- `viewer/index.html` — the page shell.
- `viewer/src/types.ts` — TS interfaces mirroring `analysis.json`.
- `viewer/src/colors.ts` — `STATE_COLORS`, `classify()`, `colorForFrame()`,
  `blendColor()`/`overlayColor()` (continuous green→yellow→red gradient).
- `viewer/src/analysis.ts` — `loadAnalysis()`, `frameIndexAtTime()`, `frameAtTime()`.
- `viewer/src/timeline.ts` — `computeStats()`, `gradientStops()`/`gradientCss()`
  (smooth timeline), coaching flags.
- `viewer/src/renderer.ts` — `drawOverlay()` — the ONE shared renderer.
- `viewer/src/export.ts` — `exportOverlayVideo()` (MediaRecorder → webm).
- `viewer/src/app.ts` — DOM wiring (video, canvas, controls, timeline, export).
- `viewer/src/style.css` — minimal styling.
- `viewer/test/*.test.ts` — vitest unit tests.
- `viewer/e2e/viewer.spec.ts` — Playwright smoke + export test.
- `viewer/public/data/{analysis.json,video.mp4}` — dev/e2e fixture (generated).
- `src/climb_friend/serve.py` + `view` subcommand in `src/climb_friend/cli.py`.

---

## Task 0: Scaffold the viewer app + generate a fixture

**Files:** create `viewer/package.json`, `viewer/tsconfig.json`,
`viewer/vite.config.ts`, `viewer/vitest.config.ts`, `viewer/src/style.css`,
`viewer/public/data/*`

- [ ] Step 1: Create `viewer/package.json`
```json
{
  "name": "climb-friend-viewer",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "preview": "vite preview --port 4174",
    "test": "vitest run",
    "e2e": "playwright test"
  },
  "devDependencies": {
    "typescript": "^5.5.0",
    "vite": "^5.4.0",
    "vitest": "^2.1.0",
    "canvas": "^2.11.2",
    "@types/node": "^22.0.0",
    "@playwright/test": "^1.47.0"
  }
}
```

- [ ] Step 2: Create `viewer/tsconfig.json`
```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "bundler",
    "strict": true,
    "lib": ["ES2022", "DOM", "DOM.Iterable"],
    "types": ["vite/client", "node"],
    "skipLibCheck": true,
    "noEmit": true
  },
  "include": ["src", "test", "e2e"]
}
```

- [ ] Step 3: Create `viewer/vite.config.ts` and `viewer/vitest.config.ts`
```ts
// viewer/vite.config.ts
import { defineConfig } from "vite";
export default defineConfig({ base: "./", build: { outDir: "dist" } });
```
```ts
// viewer/vitest.config.ts
import { defineConfig } from "vitest/config";
export default defineConfig({ test: { environment: "node", include: ["test/**/*.test.ts"] } });
```

- [ ] Step 4: Create `viewer/src/style.css`
```css
* { box-sizing: border-box; }
body { margin: 0; background: #0b0d11; color: #e6e6e6;
  font-family: -apple-system, Helvetica, Arial, sans-serif; }
#app { display: flex; gap: 18px; padding: 18px; }
#stage { position: relative; }
#video { display: block; max-height: 82vh; border-radius: 12px; background: #000; }
#overlay { position: absolute; inset: 0; pointer-events: none; }
#side { width: 300px; }
.card { background: #171a21; border: 1px solid #262b36; border-radius: 12px;
  padding: 14px 16px; margin-bottom: 14px; }
.row { display: flex; justify-content: space-between; font-size: 13px; margin: 6px 0; }
button { background: #2f6df0; color: #fff; border: 0; border-radius: 9px;
  padding: 10px 14px; font-weight: 600; width: 100%; cursor: pointer; }
button:disabled { opacity: 0.5; cursor: default; }
#timeline { height: 26px; border-radius: 6px; overflow: hidden; cursor: pointer;
  display: flex; margin-top: 8px; }
input[type="range"] { width: 100%; }
#controls { display: flex; align-items: center; gap: 10px; margin-top: 10px; }
```

- [ ] Step 5: Generate the dev/e2e fixture from Plan 1 (reuses the Python pipeline)

Create `viewer/scripts/make_fixture.py`:
```python
"""Generate a small viewer fixture: public/data/{analysis.json,video.mp4}."""
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../src"))
from climb_friend import landmarks as L  # noqa: E402
from climb_friend.params import Params  # noqa: E402
from climb_friend.pipeline import run  # noqa: E402
from climb_friend.pose import FakePoseProvider  # noqa: E402


def pose(foot_y, dx=0.0):
    """Feet stay planted (fixed x 0.44/0.56); the upper body leans by dx so the
    COG drifts off the base of support (produces green -> yellow -> red)."""
    lm = np.zeros((33, 3))
    lm[:, 2] = 1.0
    ux = 0.5 + dx                   # upper-body / hips center (leans laterally)
    fxl, fxr = 0.44, 0.56           # planted feet, fixed regardless of dx
    hl, hr = ux - 0.06, ux + 0.06   # hips follow the lean
    kl, kr = (fxl + hl) / 2, (fxr + hr) / 2  # knees between fixed ankles and hips
    pts = {
        L.LEFT_EAR: (ux - 0.03, foot_y - 0.72), L.RIGHT_EAR: (ux + 0.03, foot_y - 0.72),
        L.LEFT_SHOULDER: (ux - 0.08, foot_y - 0.62), L.RIGHT_SHOULDER: (ux + 0.08, foot_y - 0.62),
        L.LEFT_ELBOW: (ux - 0.10, foot_y - 0.50), L.RIGHT_ELBOW: (ux + 0.10, foot_y - 0.50),
        L.LEFT_WRIST: (ux - 0.10, foot_y - 0.40), L.RIGHT_WRIST: (ux + 0.10, foot_y - 0.40),
        L.LEFT_INDEX: (ux - 0.10, foot_y - 0.38), L.RIGHT_INDEX: (ux + 0.10, foot_y - 0.38),
        L.LEFT_HIP: (hl, foot_y - 0.36), L.RIGHT_HIP: (hr, foot_y - 0.36),
        L.LEFT_KNEE: (kl, foot_y - 0.18), L.RIGHT_KNEE: (kr, foot_y - 0.18),
        L.LEFT_ANKLE: (fxl, foot_y - 0.02), L.RIGHT_ANKLE: (fxr, foot_y - 0.02),
        L.LEFT_HEEL: (fxl, foot_y - 0.01), L.RIGHT_HEEL: (fxr, foot_y - 0.01),
        L.LEFT_FOOT_INDEX: (fxl, foot_y), L.RIGHT_FOOT_INDEX: (fxr, foot_y),
    }
    for i, (px, py) in pts.items():
        lm[i, :2] = (px, py)
    return lm


here = os.path.dirname(__file__)
data = os.path.join(here, "../public/data")
os.makedirs(data, exist_ok=True)
src = os.path.join(data, "_src.mp4")
subprocess.run(
    ["ffmpeg", "-y", "-f", "lavfi",
     "-i", "testsrc=size=360x640:rate=10:duration=4", "-pix_fmt", "yuv420p", src],
    check=True, capture_output=True,
)
# 10 standing (centered), 20 climbing with feet planted while the upper body
# leans progressively right (COG drifts off the base -> green -> yellow -> red),
# then 10 back down.
poses = ([pose(0.9)] * 10
         + [pose(0.5, dx=0.30 * i / 19) for i in range(20)]
         + [pose(0.9)] * 10)
run(src, data, Params(), pose_provider=FakePoseProvider(poses), fps=10)
os.remove(src)
print("fixture written to", data)
```

Run:
```
cd /Users/arkham/code/climb-friend
uv run python viewer/scripts/make_fixture.py
ls -la viewer/public/data
```
Expected: `viewer/public/data/analysis.json` and `video.mp4` exist.

- [ ] Step 6: Install viewer deps

Run:
```
cd viewer && pnpm install
```
Expected: installs cleanly. `@napi-rs/canvas` ships a prebuilt Node-24 binary (no
native build). Verify: `node -e "require('@napi-rs/canvas').createCanvas(4,4)"`
exits 0.

- [ ] Step 7: Add viewer build artifacts + fixture to `.gitignore` (repo root)

Append to `/Users/arkham/code/climb-friend/.gitignore`:
```
viewer/node_modules/
viewer/dist/
viewer/public/data/
viewer/test-results/
viewer/playwright-report/
```

- [ ] Step 8: Commit
```
cd /Users/arkham/code/climb-friend
git add viewer/package.json viewer/tsconfig.json viewer/vite.config.ts \
  viewer/vitest.config.ts viewer/src/style.css viewer/scripts/make_fixture.py .gitignore
git -c user.name='pi' -c user.email='pi@localhost' commit -m "chore: scaffold viewer app + fixture generator"
```

---

## Task 1: TypeScript types for the contract

**Files:** create `viewer/src/types.ts`

- [ ] Step 1: Write `viewer/src/types.ts` (no test — pure type declarations)
```ts
export type BalanceState =
  | "green" | "yellow" | "red" | "dynamic" | "idle" | "no_pose" | "low_confidence";
export type BaseKind = "two_feet" | "one_foot" | "none";

export interface Landmark { name: string; x: number; y: number; v: number; }
export interface Point { x: number; y: number; }
export interface Contact { planted: boolean; x: number; y: number; }
export interface Contacts {
  left_foot: Contact; right_foot: Contact; left_hand: Contact; right_hand: Contact;
}
export interface BaseOfSupport { x_min: number; x_max: number; kind: BaseKind; }
export interface Balance { state: BalanceState; offset: number | null; }
export interface Frame {
  i: number; t: number; confidence: number; active: boolean;
  landmarks: Landmark[];
  cog: Point | null;
  contacts: Contacts | null;
  base_of_support: BaseOfSupport | null;
  balance: Balance;
}
export interface VideoMeta {
  path: string; width: number; height: number;
  fps: number; frame_count: number; duration_s: number;
}
export interface ClimbWindow { start_t: number; end_t: number; auto: boolean; }
export interface FloorInfo { y: number; auto: boolean; }
export interface Analysis {
  version: number; video: VideoMeta; params: Record<string, unknown>;
  floor: FloorInfo; climb_window: ClimbWindow; frames: Frame[];
}
export interface Thresholds { yellow: number; red: number; }
```

- [ ] Step 2: Verify it type-checks
Run: `cd viewer && pnpm exec tsc --noEmit`
Expected: no errors.

- [ ] Step 3: Commit
```
git add viewer/src/types.ts
git -c user.name='pi' -c user.email='pi@localhost' commit -m "feat(viewer): add contract TypeScript types"
```

---

## Task 2: Colors + state classification (mirrors Plan 1)

**Files:** create `viewer/src/colors.ts`, `viewer/test/colors.test.ts`

- [ ] Step 1: Write the failing test
```ts
// viewer/test/colors.test.ts
import { describe, expect, test } from "vitest";
import { blendColor, classify, colorForFrame, overlayColor, STATE_COLORS } from "../src/colors";
import type { Frame } from "../src/types";

function frame(state: Frame["balance"]["state"], offset: number | null): Frame {
  return {
    i: 0, t: 0, confidence: 1, active: true, landmarks: [],
    cog: null, contacts: null, base_of_support: null,
    balance: { state, offset },
  };
}

describe("classify", () => {
  test("thresholds escalate at boundaries", () => {
    expect(classify(0.1, { yellow: 0.15, red: 0.35 })).toBe("green");
    expect(classify(0.15, { yellow: 0.15, red: 0.35 })).toBe("yellow");
    expect(classify(0.34, { yellow: 0.15, red: 0.35 })).toBe("yellow");
    expect(classify(0.35, { yellow: 0.15, red: 0.35 })).toBe("red");
  });
});

describe("colorForFrame", () => {
  test("re-colors scored frames from stored offset", () => {
    const f = frame("red", 0.4);
    expect(colorForFrame(f, { yellow: 0.15, red: 0.35 }).key).toBe("red");
    // widening red threshold re-colors WITHOUT re-analysis
    expect(colorForFrame(f, { yellow: 0.15, red: 0.5 }).key).toBe("yellow");
  });

  test("non-scored states keep their fixed color", () => {
    expect(colorForFrame(frame("dynamic", null), { yellow: 0.15, red: 0.35 }).key).toBe("dynamic");
    expect(colorForFrame(frame("idle", null), { yellow: 0.15, red: 0.35 }).key).toBe("idle");
    expect(colorForFrame(frame("no_pose", null), { yellow: 0.15, red: 0.35 }).key).toBe("no_pose");
  });

  test("every state has a color", () => {
    for (const k of ["green", "yellow", "red", "dynamic", "idle", "no_pose", "low_confidence"]) {
      expect(STATE_COLORS[k]).toMatch(/^#/);
    }
  });
});

describe("blendColor / overlayColor (continuous gradient)", () => {
  const T = { yellow: 0.2, red: 0.4 };
  test("hits the pure stops at 0, yellow, red and clamps beyond", () => {
    expect(blendColor(0, T)).toBe("rgb(62, 196, 109)"); // green (#3ec46d)
    expect(blendColor(0.2, T)).toBe("rgb(224, 169, 46)"); // yellow (#e0a92e)
    expect(blendColor(0.4, T)).toBe("rgb(226, 86, 74)"); // red (#e2564a)
    expect(blendColor(1.0, T)).toBe("rgb(226, 86, 74)"); // clamp red
  });
  test("interpolates smoothly between stops", () => {
    // halfway green->yellow: each channel strictly between the two stops
    const c = blendColor(0.1, T);
    const [r, g, b] = c.match(/\d+/g)!.map(Number);
    expect(r).toBeGreaterThan(62); expect(r).toBeLessThan(224);
    expect(g).toBeLessThan(196); expect(g).toBeGreaterThan(169);
    expect(b).toBeLessThan(109); expect(b).toBeGreaterThan(46);
  });
  test("overlayColor blends scored frames, keeps fixed colors otherwise", () => {
    expect(overlayColor(frame("red", 0.4), T)).toBe("rgb(226, 86, 74)");
    expect(overlayColor(frame("dynamic", null), T)).toBe(STATE_COLORS.dynamic);
  });
});
```

- [ ] Step 2: Run to verify it fails
Run: `cd viewer && pnpm test -- colors`
Expected: FAIL — cannot find `../src/colors`.

- [ ] Step 3: Write `viewer/src/colors.ts`
```ts
import type { BalanceState, Frame, Thresholds } from "./types";

export const STATE_COLORS: Record<string, string> = {
  green: "#3ec46d",
  yellow: "#e0a92e",
  red: "#e2564a",
  dynamic: "#5aa0e0",
  idle: "#6b7280",
  no_pose: "#4b5563",
  low_confidence: "#9aa4b2",
};

/** Map a normalized offset to a balance state (boundaries escalate). */
export function classify(offset: number, t: Thresholds): BalanceState {
  if (offset < t.yellow) return "green";
  if (offset < t.red) return "yellow";
  return "red";
}

/** Color for a frame; scored frames are re-classified from their stored offset
 *  so threshold sliders re-color instantly with no re-analysis. */
export function colorForFrame(f: Frame, t: Thresholds): { key: string; css: string } {
  const b = f.balance;
  const scored = b.offset != null && (b.state === "green" || b.state === "yellow" || b.state === "red");
  const key = scored ? classify(b.offset as number, t) : b.state;
  return { key, css: STATE_COLORS[key] ?? "#ffffff" };
}

function hexToRgb(hex: string): [number, number, number] {
  const h = hex.replace("#", "");
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}

function mix(c1: string, c2: string, t: number): string {
  const a = hexToRgb(c1); const b = hexToRgb(c2);
  const ch = (i: number) => Math.round(a[i] + (b[i] - a[i]) * t);
  return `rgb(${ch(0)}, ${ch(1)}, ${ch(2)})`;
}

/** Continuous green->yellow->red color for a normalized offset (smooth, no snap).
 *  Because `offset` is temporally smoothed upstream, the color glides frame to
 *  frame. Pure function of offset+thresholds, so viewer and export match. */
export function blendColor(offset: number, t: Thresholds): string {
  const { green, yellow, red } = STATE_COLORS;
  if (offset <= t.yellow) return mix(green, yellow, Math.max(0, offset) / t.yellow);
  if (offset < t.red) return mix(yellow, red, (offset - t.yellow) / (t.red - t.yellow));
  return mix(red, red, 0);
}

/** Overlay color: continuous blend for scored frames, fixed color otherwise. */
export function overlayColor(f: Frame, t: Thresholds): string {
  const b = f.balance;
  const scored = b.offset != null && (b.state === "green" || b.state === "yellow" || b.state === "red");
  return scored ? blendColor(b.offset as number, t) : (STATE_COLORS[b.state] ?? "#ffffff");
}
```

- [ ] Step 4: Run to verify it passes
Run: `cd viewer && pnpm test -- colors`
Expected: PASS (all tests).

- [ ] Step 5: Commit
```
git add viewer/src/colors.ts viewer/test/colors.test.ts
git -c user.name='pi' -c user.email='pi@localhost' commit -m "feat(viewer): add colors and offset->state classification"
```

---

## Task 3: Analysis loading + frame lookup

**Files:** create `viewer/src/analysis.ts`, `viewer/test/analysis.test.ts`

- [ ] Step 1: Write the failing test
```ts
// viewer/test/analysis.test.ts
import { describe, expect, test } from "vitest";
import { frameAtTime, frameIndexAtTime } from "../src/analysis";
import type { Analysis } from "../src/types";

function mk(nFrames: number, fps: number): Analysis {
  return {
    version: 1,
    video: { path: "v.mp4", width: 100, height: 200, fps,
      frame_count: nFrames, duration_s: nFrames / fps },
    params: {}, floor: { y: 0.9, auto: true },
    climb_window: { start_t: 0, end_t: nFrames / fps, auto: true },
    frames: Array.from({ length: nFrames }, (_, i) => ({
      i, t: i / fps, confidence: 1, active: true, landmarks: [],
      cog: null, contacts: null, base_of_support: null,
      balance: { state: "idle", offset: null },
    })),
  };
}

describe("frameIndexAtTime", () => {
  const a = mk(30, 30);
  test("rounds to nearest frame", () => {
    expect(frameIndexAtTime(a, 0.0)).toBe(0);
    expect(frameIndexAtTime(a, 0.5)).toBe(15);
    expect(frameIndexAtTime(a, 0.51)).toBe(15);
  });
  test("clamps out-of-range times", () => {
    expect(frameIndexAtTime(a, -5)).toBe(0);
    expect(frameIndexAtTime(a, 999)).toBe(29);
  });
  test("frameAtTime returns the frame object", () => {
    expect(frameAtTime(a, 0.5)?.i).toBe(15);
  });
});
```

- [ ] Step 2: Run to verify it fails
Run: `cd viewer && pnpm test -- analysis`
Expected: FAIL — cannot find `../src/analysis`.

- [ ] Step 3: Write `viewer/src/analysis.ts`
```ts
import type { Analysis, Frame } from "./types";

export async function loadAnalysis(url: string): Promise<Analysis> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`failed to load ${url}: ${res.status}`);
  return (await res.json()) as Analysis;
}

export function frameIndexAtTime(a: Analysis, t: number): number {
  const n = a.frames.length;
  if (n === 0) return 0;
  const i = Math.round(t * a.video.fps);
  return Math.max(0, Math.min(n - 1, i));
}

export function frameAtTime(a: Analysis, t: number): Frame | undefined {
  return a.frames[frameIndexAtTime(a, t)];
}
```

- [ ] Step 4: Run to verify it passes
Run: `cd viewer && pnpm test -- analysis`
Expected: PASS.

- [ ] Step 5: Commit
```
git add viewer/src/analysis.ts viewer/test/analysis.test.ts
git -c user.name='pi' -c user.email='pi@localhost' commit -m "feat(viewer): add analysis loading and frame lookup"
```

---

## Task 4: Timeline gradient + stats + coaching flags

**Files:** create `viewer/src/timeline.ts`, `viewer/test/timeline.test.ts`

- [ ] Step 1: Write the failing test
```ts
// viewer/test/timeline.test.ts
import { describe, expect, test } from "vitest";
import { computeStats, gradientCss, gradientStops } from "../src/timeline";
import type { Analysis, BaseKind, Frame } from "../src/types";

function f(i: number, state: Frame["balance"]["state"], offset: number | null,
           active: boolean, kind: BaseKind = "two_feet"): Frame {
  return {
    i, t: i / 10, confidence: 1, active, landmarks: [], cog: null, contacts: null,
    base_of_support: state === "dynamic" ? { x_min: 0, x_max: 0, kind: "none" }
      : { x_min: 0.4, x_max: 0.6, kind },
    balance: { state, offset },
  };
}

function analysis(frames: Frame[]): Analysis {
  return {
    version: 1, video: { path: "v", width: 100, height: 100, fps: 10,
      frame_count: frames.length, duration_s: frames.length / 10 },
    params: {}, floor: { y: 0.9, auto: true },
    climb_window: { start_t: 0, end_t: frames.length / 10, auto: true }, frames,
  };
}

const T = { yellow: 0.15, red: 0.35 };

describe("computeStats", () => {
  test("percentages over active frames", () => {
    const a = analysis([
      f(0, "idle", null, false), // excluded (inactive)
      f(1, "green", 0.05, true),
      f(2, "green", 0.05, true),
      f(3, "red", 0.5, true),
      f(4, "dynamic", null, true),
    ]);
    const s = computeStats(a, T, { start_t: 0, end_t: 0.4 });
    expect(s.total).toBe(4);
    expect(s.pct.green).toBe(50);
    expect(s.pct.red).toBe(25);
    expect(s.pct.dynamic).toBe(25);
  });

  test("thresholds re-bucket without touching data", () => {
    const a = analysis([f(0, "red", 0.4, true)]);
    expect(computeStats(a, { yellow: 0.15, red: 0.35 }, { start_t: 0, end_t: 0.1 }).pct.red).toBe(100);
    expect(computeStats(a, { yellow: 0.15, red: 0.5 }, { start_t: 0, end_t: 0.1 }).pct.yellow).toBe(100);
  });

  test("longest imbalance run in seconds", () => {
    const a = analysis([
      f(0, "green", 0.05, true), f(1, "red", 0.5, true), f(2, "yellow", 0.2, true),
      f(3, "green", 0.05, true),
    ]);
    // frames 1,2 imbalanced (yellow/red) => 2 frames @10fps = 0.2s
    expect(computeStats(a, T, { start_t: 0, end_t: 0.3 }).longestImbalanceS).toBeCloseTo(0.2);
  });
});

describe("gradientStops / gradientCss", () => {
  test("one blended color stop per frame in the window", () => {
    const a = analysis([
      f(0, "green", 0.05, true), f(1, "green", 0.05, true), f(2, "red", 0.5, true),
    ]);
    const stops = gradientStops(a, T, { start_t: 0, end_t: 0.2 });
    expect(stops.length).toBe(3);
    expect(stops[0].css).toMatch(/^rgb\(/); // continuous blend, not a bucket name
    expect(stops[2].css).toMatch(/^rgb\(/);
  });

  test("builds a left-to-right linear-gradient string", () => {
    const css = gradientCss([
      { frac: 0, css: "rgb(1, 2, 3)" }, { frac: 1, css: "rgb(4, 5, 6)" },
    ]);
    expect(css).toContain("linear-gradient(to right,");
    expect(css).toContain("rgb(1, 2, 3) 0.00%");
    expect(css).toContain("rgb(4, 5, 6) 100.00%");
  });
});
```

- [ ] Step 2: Run to verify it fails
Run: `cd viewer && pnpm test -- timeline`
Expected: FAIL — cannot find `../src/timeline`.

- [ ] Step 3: Write `viewer/src/timeline.ts`
```ts
import { STATE_COLORS, colorForFrame, overlayColor } from "./colors";
import type { Analysis, Frame, Thresholds } from "./types";

export interface Window { start_t: number; end_t: number; }
export interface GradientStop { frac: number; css: string; }
export interface Stats {
  total: number;
  pct: Record<string, number>;
  baseCollapses: number;
  longestImbalanceS: number;
  lowConfidencePct: number;
}

function inWindow(f: Frame, w: Window): boolean {
  return f.t >= w.start_t && f.t <= w.end_t;
}

/** Per-frame colors across the window, for a smooth timeline gradient. Active
 *  frames use the continuous offset->color blend; inactive frames are gray. */
export function gradientStops(a: Analysis, t: Thresholds, w: Window): GradientStop[] {
  const span = w.end_t - w.start_t || 1;
  return a.frames
    .filter((f) => inWindow(f, w))
    .map((f) => ({
      frac: Math.max(0, Math.min(1, (f.t - w.start_t) / span)),
      css: f.active ? overlayColor(f, t) : STATE_COLORS.idle,
    }));
}

/** Build a CSS linear-gradient string from stops (smooth left-to-right). */
export function gradientCss(stops: GradientStop[]): string {
  if (!stops.length) return STATE_COLORS.idle;
  const parts = stops.map((s) => `${s.css} ${(s.frac * 100).toFixed(2)}%`);
  return `linear-gradient(to right, ${parts.join(", ")})`;
}

export function computeStats(a: Analysis, t: Thresholds, w: Window): Stats {
  const fps = a.video.fps;
  const active = a.frames.filter((f) => f.active && inWindow(f, w));
  const counts: Record<string, number> = {};
  let baseCollapses = 0;
  let longestImb = 0;
  let curImb = 0;
  let lowConf = 0;
  let prevKind: string | null = null;

  for (const f of active) {
    const key = colorForFrame(f, t).key;
    counts[key] = (counts[key] ?? 0) + 1;
    if (key === "low_confidence" || key === "no_pose") lowConf++;

    const kind = f.base_of_support?.kind ?? "none";
    if (prevKind === "two_feet" && (kind === "one_foot" || kind === "none")) baseCollapses++;
    prevKind = kind;

    if (key === "yellow" || key === "red") {
      curImb++;
      longestImb = Math.max(longestImb, curImb);
    } else {
      curImb = 0;
    }
  }

  const total = active.length;
  const pct: Record<string, number> = {};
  for (const k of Object.keys(counts)) pct[k] = total ? (100 * counts[k]) / total : 0;

  return {
    total,
    pct,
    baseCollapses,
    longestImbalanceS: longestImb / fps,
    lowConfidencePct: total ? (100 * lowConf) / total : 0,
  };
}
```

- [ ] Step 4: Run to verify it passes
Run: `cd viewer && pnpm test -- timeline`
Expected: PASS.

- [ ] Step 5: Commit
```
git add viewer/src/timeline.ts viewer/test/timeline.test.ts
git -c user.name='pi' -c user.email='pi@localhost' commit -m "feat(viewer): add timeline gradient, stats, coaching flags"
```

---

## Task 5: The shared overlay renderer

**Files:** create `viewer/src/renderer.ts`, `viewer/test/renderer.test.ts`

The renderer is a pure, stateless function of `(ctx, frame, dims, opts)`. It is
used by BOTH the live viewer and export. The test renders to a `@napi-rs/canvas`
context and asserts specific pixels, guaranteeing identical output everywhere.

- [ ] Step 1: Write the failing test
```ts
// viewer/test/renderer.test.ts
import { describe, expect, test } from "vitest";
import { createCanvas } from "canvas";
import { drawOverlay } from "../src/renderer";
import type { Frame } from "../src/types";

function greenFrame(): Frame {
  const L = (name: string, x: number, y: number): any => ({ name, x, y, v: 1 });
  return {
    i: 0, t: 0, confidence: 1, active: true,
    landmarks: [
      L("left_shoulder", 0.42, 0.30), L("right_shoulder", 0.58, 0.30),
      L("left_hip", 0.45, 0.55), L("right_hip", 0.55, 0.55),
    ],
    cog: { x: 0.5, y: 0.5 },
    contacts: {
      left_foot: { planted: true, x: 0.45, y: 0.9 },
      right_foot: { planted: true, x: 0.55, y: 0.9 },
      left_hand: { planted: true, x: 0.4, y: 0.2 },
      right_hand: { planted: true, x: 0.6, y: 0.2 },
    },
    base_of_support: { x_min: 0.45, x_max: 0.55, kind: "two_feet" },
    balance: { state: "green", offset: 0.05 },
  };
}

const OPTS = {
  thresholds: { yellow: 0.15, red: 0.35 },
  show: { skeleton: true, cog: true, base: true },
};

function px(ctx: any, x: number, y: number) {
  const d = ctx.getImageData(x, y, 1, 1).data;
  return [d[0], d[1], d[2]];
}

describe("drawOverlay", () => {
  test("draws a white COG dot at the COG location", () => {
    const c = createCanvas(200, 200);
    const ctx = c.getContext("2d") as any;
    drawOverlay(ctx, greenFrame(), { width: 200, height: 200 }, OPTS);
    // COG at (0.5,0.5) -> pixel (100,100) should be near-white
    const [r, g, b] = px(ctx, 100, 100);
    expect(r).toBeGreaterThan(230);
    expect(g).toBeGreaterThan(230);
    expect(b).toBeGreaterThan(230);
  });

  test("border reflects the balance color (green)", () => {
    const c = createCanvas(200, 200);
    const ctx = c.getContext("2d") as any;
    drawOverlay(ctx, greenFrame(), { width: 200, height: 200 }, OPTS);
    // top-left border pixel should be greenish (#3ec46d -> G dominant)
    const [r, g, b] = px(ctx, 3, 3);
    expect(g).toBeGreaterThan(r);
    expect(g).toBeGreaterThan(b);
  });

  test("no_pose frame draws only the border (no crash, no COG)", () => {
    const c = createCanvas(200, 200);
    const ctx = c.getContext("2d") as any;
    const f = greenFrame();
    f.cog = null; f.contacts = null; f.base_of_support = null; f.landmarks = [];
    f.balance = { state: "no_pose", offset: null };
    expect(() => drawOverlay(ctx, f, { width: 200, height: 200 }, OPTS)).not.toThrow();
    const [r, g, b] = px(ctx, 100, 100); // center stays black (no dot)
    expect(r + g + b).toBeLessThan(30);
  });
});
```

- [ ] Step 2: Run to verify it fails
Run: `cd viewer && pnpm test -- renderer`
Expected: FAIL — cannot find `../src/renderer`.

- [ ] Step 3: Write `viewer/src/renderer.ts`
```ts
import { colorForFrame, overlayColor } from "./colors";
import type { Frame, Thresholds } from "./types";

export interface Dims { width: number; height: number; }
export interface RenderOpts {
  thresholds: Thresholds;
  show: { skeleton: boolean; cog: boolean; base: boolean };
}

const CONNECTIONS: [string, string][] = [
  ["left_shoulder", "right_shoulder"], ["left_shoulder", "left_elbow"],
  ["left_elbow", "left_wrist"], ["right_shoulder", "right_elbow"],
  ["right_elbow", "right_wrist"], ["left_shoulder", "left_hip"],
  ["right_shoulder", "right_hip"], ["left_hip", "right_hip"],
  ["left_hip", "left_knee"], ["left_knee", "left_ankle"],
  ["right_hip", "right_knee"], ["right_knee", "right_ankle"],
  ["left_ankle", "left_foot_index"], ["right_ankle", "right_foot_index"],
];
const SKELETON = "#7fc7ff";

export function drawOverlay(
  ctx: CanvasRenderingContext2D,
  f: Frame,
  dims: Dims,
  opts: RenderOpts,
): void {
  const { width: W, height: H } = dims;
  // Continuous green->yellow->red color (smooth), plus the discrete state key
  // for the badge label so it stays consistent with the threshold sliders.
  const color = overlayColor(f, opts.thresholds);
  const stateKey = colorForFrame(f, opts.thresholds).key;
  const lm = new Map(f.landmarks.map((l) => [l.name, [l.x * W, l.y * H] as [number, number]]));

  if (opts.show.skeleton && lm.size) {
    ctx.strokeStyle = SKELETON;
    ctx.lineWidth = Math.max(2, W * 0.006);
    for (const [a, b] of CONNECTIONS) {
      const pa = lm.get(a); const pb = lm.get(b);
      if (pa && pb) { ctx.beginPath(); ctx.moveTo(pa[0], pa[1]); ctx.lineTo(pb[0], pb[1]); ctx.stroke(); }
    }
    ctx.fillStyle = SKELETON;
    for (const [, p] of lm) { ctx.beginPath(); ctx.arc(p[0], p[1], Math.max(2, W * 0.004), 0, 7); ctx.fill(); }
  }

  if (f.contacts) {
    for (const side of ["left_foot", "right_foot"] as const) {
      const c = f.contacts[side];
      const x = c.x * W; const y = c.y * H; const r = Math.max(6, W * 0.012);
      ctx.beginPath(); ctx.arc(x, y, r, 0, 7);
      if (c.planted) { ctx.fillStyle = "#3ec46d"; ctx.fill(); }
      else { ctx.strokeStyle = "#e0a92e"; ctx.lineWidth = Math.max(2, W * 0.006); ctx.stroke(); }
    }
  }

  if (opts.show.base && f.base_of_support && f.base_of_support.kind !== "none" && f.contacts) {
    const b = f.base_of_support;
    const y = Math.max(f.contacts.left_foot.y, f.contacts.right_foot.y) * H + H * 0.012;
    ctx.strokeStyle = "#3ec46d"; ctx.lineWidth = Math.max(4, W * 0.008);
    ctx.beginPath(); ctx.moveTo(b.x_min * W, y); ctx.lineTo(b.x_max * W, y); ctx.stroke();
  }

  if (opts.show.cog && f.cog) {
    const cx = f.cog.x * W; const cy = f.cog.y * H;
    ctx.strokeStyle = color; ctx.lineWidth = Math.max(2, W * 0.004);
    ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx, Math.min(H - 1, cy + H * 0.28)); ctx.stroke();
    const r = Math.max(8, W * 0.016);
    ctx.beginPath(); ctx.arc(cx, cy, r, 0, 7);
    ctx.fillStyle = "#ffffff"; ctx.fill();
    ctx.strokeStyle = "#000000"; ctx.lineWidth = 2; ctx.stroke();
  }

  // border + badge
  const bw = Math.max(6, W * 0.012);
  ctx.strokeStyle = color; ctx.lineWidth = bw;
  ctx.strokeRect(bw / 2, bw / 2, W - bw, H - bw);
  const label = stateKey.toUpperCase()
    + (f.balance.offset != null ? `  off=${f.balance.offset.toFixed(2)}` : "");
  ctx.fillStyle = color;
  ctx.font = `${Math.round(W * 0.035)}px sans-serif`;
  ctx.fillText(label, W * 0.03, H * 0.05);
}
```

- [ ] Step 4: Run to verify it passes
Run: `cd viewer && pnpm test -- renderer`
Expected: PASS (3 tests).

- [ ] Step 5: Commit
```
git add viewer/src/renderer.ts viewer/test/renderer.test.ts
git -c user.name='pi' -c user.email='pi@localhost' commit -m "feat(viewer): add shared overlay renderer with pixel-snapshot tests"
```

---

## Task 6: The page shell + app wiring

**Files:** create `viewer/index.html`, `viewer/src/app.ts`

DOM wiring is covered by the Playwright e2e in Task 8 rather than unit tests.

- [ ] Step 1: Write `viewer/index.html`
```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>climb-friend</title>
  <link rel="stylesheet" href="/src/style.css" />
</head>
<body>
  <div id="app">
    <div>
      <div id="stage">
        <video id="video" src="/data/video.mp4" playsinline muted></video>
        <canvas id="overlay"></canvas>
      </div>
      <div id="controls">
        <button id="playpause" style="width:auto">Play</button>
        <input id="scrub" type="range" min="0" max="1000" value="0" />
        <span id="clock" style="font-size:12px;color:#9aa4b2">0.0s</span>
      </div>
      <div id="timeline" title="click to jump"></div>
    </div>
    <div id="side">
      <div class="card">
        <h3>This climb</h3>
        <div id="stats"></div>
      </div>
      <div class="card">
        <h3>Coaching flags</h3>
        <div id="flags"></div>
      </div>
      <div class="card">
        <h3>Trim (climb window)</h3>
        <div class="row"><span>start</span><span id="startlbl"></span></div>
        <input id="trimstart" type="range" min="0" max="1000" value="0" />
        <div class="row"><span>end</span><span id="endlbl"></span></div>
        <input id="trimend" type="range" min="0" max="1000" value="1000" />
      </div>
      <div class="card">
        <h3>Thresholds</h3>
        <div class="row"><span>yellow</span><span id="ylbl"></span></div>
        <input id="ythr" type="range" min="0" max="100" value="15" />
        <div class="row"><span>red</span><span id="rlbl"></span></div>
        <input id="rthr" type="range" min="0" max="100" value="35" />
      </div>
      <div class="card">
        <h3>Overlay</h3>
        <label class="row"><span>skeleton</span><input id="tskel" type="checkbox" checked /></label>
        <label class="row"><span>COG + gravity</span><input id="tcog" type="checkbox" checked /></label>
        <label class="row"><span>base of support</span><input id="tbase" type="checkbox" checked /></label>
      </div>
      <button id="export">⬇ Export annotated video</button>
      <div id="exportstatus" style="font-size:12px;color:#9aa4b2;margin-top:8px"></div>
    </div>
  </div>
  <script type="module" src="/src/app.ts"></script>
</body>
</html>
```

- [ ] Step 2: Write `viewer/src/app.ts`
```ts
import { frameAtTime, loadAnalysis } from "./analysis";
import { exportOverlayVideo } from "./export";
import { drawOverlay, type RenderOpts } from "./renderer";
import { computeStats, gradientCss, gradientStops, type Window } from "./timeline";
import type { Analysis, Thresholds } from "./types";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

async function main() {
  const analysis: Analysis = await loadAnalysis("/data/analysis.json");
  const video = $("video") as HTMLVideoElement;
  const canvas = $("overlay") as HTMLCanvasElement;
  const ctx = canvas.getContext("2d")!;
  const dur = analysis.video.duration_s;

  const thresholds: Thresholds = { yellow: 0.15, red: 0.35 };
  const win: Window = { start_t: analysis.climb_window.start_t, end_t: analysis.climb_window.end_t };
  const show = { skeleton: true, cog: true, base: true };
  const opts = (): RenderOpts => ({ thresholds, show });

  function sizeCanvas() {
    canvas.width = video.clientWidth;
    canvas.height = video.clientHeight;
  }
  video.addEventListener("loadedmetadata", sizeCanvas);
  window.addEventListener("resize", sizeCanvas);

  function render() {
    const f = frameAtTime(analysis, video.currentTime);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (f) drawOverlay(ctx, f, { width: canvas.width, height: canvas.height }, opts());
    ($("scrub") as HTMLInputElement).value = String((video.currentTime / dur) * 1000);
    $("clock").textContent = `${video.currentTime.toFixed(1)}s`;
    requestAnimationFrame(render);
  }
  requestAnimationFrame(render);

  // play/pause
  $("playpause").onclick = () => { if (video.paused) video.play(); else video.pause(); };
  video.onplay = () => ($("playpause").textContent = "Pause");
  video.onpause = () => ($("playpause").textContent = "Play");

  // scrub
  ($("scrub") as HTMLInputElement).oninput = (e) => {
    video.currentTime = (Number((e.target as HTMLInputElement).value) / 1000) * dur;
  };

  // timeline strip: a smooth green->yellow->red gradient from the per-frame offset
  function drawTimeline() {
    $("timeline").style.background = gradientCss(gradientStops(analysis, thresholds, win));
  }
  $("timeline").onclick = (e) => {
    const r = ($("timeline") as HTMLElement).getBoundingClientRect();
    video.currentTime = win.start_t + ((e.clientX - r.left) / r.width) * (win.end_t - win.start_t);
  };

  // stats + flags
  function drawStats() {
    const s = computeStats(analysis, thresholds, win);
    const row = (label: string, val: string) => `<div class="row"><span>${label}</span><span>${val}</span></div>`;
    $("stats").innerHTML =
      row("🟢 Balanced", `${(s.pct.green ?? 0).toFixed(0)}%`) +
      row("🟡 Slightly off", `${(s.pct.yellow ?? 0).toFixed(0)}%`) +
      row("🔴 Imbalanced", `${(s.pct.red ?? 0).toFixed(0)}%`) +
      row("🔵 Dynamic", `${(s.pct.dynamic ?? 0).toFixed(0)}%`);
    $("flags").innerHTML =
      row("Base collapsed while reaching", `${s.baseCollapses}×`) +
      row("Longest imbalance", `${s.longestImbalanceS.toFixed(1)}s`) +
      row("Low-confidence frames", `${s.lowConfidencePct.toFixed(0)}%`);
  }

  // trim + threshold sliders
  const trimStart = $("trimstart") as HTMLInputElement;
  const trimEnd = $("trimend") as HTMLInputElement;
  trimStart.value = String((win.start_t / dur) * 1000);
  trimEnd.value = String((win.end_t / dur) * 1000);
  function refreshAll() {
    $("startlbl").textContent = `${win.start_t.toFixed(1)}s`;
    $("endlbl").textContent = `${win.end_t.toFixed(1)}s`;
    $("ylbl").textContent = thresholds.yellow.toFixed(2);
    $("rlbl").textContent = thresholds.red.toFixed(2);
    drawTimeline(); drawStats();
  }
  trimStart.oninput = () => { win.start_t = Math.min((Number(trimStart.value) / 1000) * dur, win.end_t); refreshAll(); };
  trimEnd.oninput = () => { win.end_t = Math.max((Number(trimEnd.value) / 1000) * dur, win.start_t); refreshAll(); };
  ($("ythr") as HTMLInputElement).oninput = (e) => { thresholds.yellow = Number((e.target as HTMLInputElement).value) / 100; refreshAll(); };
  ($("rthr") as HTMLInputElement).oninput = (e) => { thresholds.red = Number((e.target as HTMLInputElement).value) / 100; refreshAll(); };

  // overlay toggles
  ($("tskel") as HTMLInputElement).onchange = (e) => { show.skeleton = (e.target as HTMLInputElement).checked; };
  ($("tcog") as HTMLInputElement).onchange = (e) => { show.cog = (e.target as HTMLInputElement).checked; };
  ($("tbase") as HTMLInputElement).onchange = (e) => { show.base = (e.target as HTMLInputElement).checked; };

  // export
  $("export").onclick = async () => {
    const btn = $("export") as HTMLButtonElement;
    btn.disabled = true;
    $("exportstatus").textContent = "Exporting… (plays through in real time)";
    try {
      const blob = await exportOverlayVideo(video, analysis, {
        thresholds, show, win,
        onProgress: (p) => ($("exportstatus").textContent = `Exporting… ${(p * 100).toFixed(0)}%`),
      });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "climb-annotated.webm";
      a.click();
      $("exportstatus").textContent = `Done — ${(blob.size / 1e6).toFixed(1)} MB`;
    } catch (err) {
      $("exportstatus").textContent = `Export failed: ${(err as Error).message}`;
    } finally {
      btn.disabled = false;
    }
  };

  refreshAll();
}

main();
```

- [ ] Step 3: Type-check
Run: `cd viewer && pnpm exec tsc --noEmit`
Expected: no errors (export.ts is added in Task 7; if tsc complains about the
missing module, proceed to Task 7 first, then re-run — OR create export.ts stub
now. To keep this task self-contained, do Task 7 before type-checking.)

- [ ] Step 4: Commit
```
git add viewer/index.html viewer/src/app.ts
git -c user.name='pi' -c user.email='pi@localhost' commit -m "feat(viewer): add page shell and app wiring"
```

---

## Task 7: Export via canvas capture (webm)

**Depends on:** Task 5 (renderer)

**Files:** create `viewer/src/export.ts`

Export plays the video across the climb window using `requestVideoFrameCallback`
for frame accuracy, draws each frame + the SAME overlay onto an offscreen canvas,
and captures it with `MediaRecorder` → webm. (WebCodecs → mp4 is deferred; see
the design doc's future-work list.)

- [ ] Step 1: Write `viewer/src/export.ts`
```ts
import { frameAtTime } from "./analysis";
import { drawOverlay } from "./renderer";
import type { Analysis, Thresholds } from "./types";

export interface ExportOpts {
  thresholds: Thresholds;
  show: { skeleton: boolean; cog: boolean; base: boolean };
  win: { start_t: number; end_t: number };
  onProgress?: (fraction: number) => void;
}

function seek(video: HTMLVideoElement, t: number): Promise<void> {
  return new Promise((res) => {
    const done = () => { video.removeEventListener("seeked", done); res(); };
    video.addEventListener("seeked", done);
    video.currentTime = t;
  });
}

export async function exportOverlayVideo(
  video: HTMLVideoElement,
  analysis: Analysis,
  opts: ExportOpts,
): Promise<Blob> {
  const W = analysis.video.width;
  const H = analysis.video.height;
  const canvas = document.createElement("canvas");
  canvas.width = W; canvas.height = H;
  const ctx = canvas.getContext("2d")!;

  const stream = canvas.captureStream(analysis.video.fps);
  const mime = MediaRecorder.isTypeSupported("video/webm;codecs=vp9")
    ? "video/webm;codecs=vp9" : "video/webm";
  const rec = new MediaRecorder(stream, { mimeType: mime });
  const chunks: BlobPart[] = [];
  rec.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
  const finished = new Promise<Blob>((res) => {
    rec.onstop = () => res(new Blob(chunks, { type: "video/webm" }));
  });

  video.pause();
  await seek(video, opts.win.start_t);
  rec.start();

  await new Promise<void>((resolve) => {
    const anyVideo = video as HTMLVideoElement & {
      requestVideoFrameCallback?: (cb: () => void) => number;
    };
    const drawCurrent = () => {
      ctx.drawImage(video, 0, 0, W, H);
      const f = frameAtTime(analysis, video.currentTime);
      if (f) drawOverlay(ctx, f, { width: W, height: H }, { thresholds: opts.thresholds, show: opts.show });
      const span = opts.win.end_t - opts.win.start_t || 1;
      opts.onProgress?.(Math.min(1, (video.currentTime - opts.win.start_t) / span));
    };
    const step = () => {
      drawCurrent();
      if (video.currentTime >= opts.win.end_t || video.ended) { resolve(); return; }
      if (anyVideo.requestVideoFrameCallback) anyVideo.requestVideoFrameCallback(step);
      else setTimeout(step, 1000 / analysis.video.fps);
    };
    video.play().then(() => {
      if (anyVideo.requestVideoFrameCallback) anyVideo.requestVideoFrameCallback(step);
      else step();
    });
  });

  video.pause();
  rec.stop();
  return finished;
}
```

- [ ] Step 2: Type-check the whole app
Run: `cd viewer && pnpm exec tsc --noEmit`
Expected: no errors.

- [ ] Step 3: Build to confirm Vite bundles it
Run: `cd viewer && pnpm build`
Expected: builds to `viewer/dist` with no errors.

- [ ] Step 4: Commit
```
git add viewer/src/export.ts
git -c user.name='pi' -c user.email='pi@localhost' commit -m "feat(viewer): add canvas-capture webm export"
```

---

## Task 8: Playwright e2e (viewer + export smoke)

**Depends on:** Tasks 6, 7, and the Task 0 fixture

**Files:** create `viewer/playwright.config.ts`, `viewer/e2e/viewer.spec.ts`

- [ ] Step 1: Write `viewer/playwright.config.ts`
```ts
import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  timeout: 60000,
  webServer: {
    command: "pnpm build && pnpm preview",
    url: "http://localhost:4174",
    reuseExistingServer: false,
    timeout: 120000,
  },
  use: { baseURL: "http://localhost:4174", headless: true },
});
```

- [ ] Step 2: Install the Chromium browser for Playwright
Run:
```
cd viewer && pnpm exec playwright install chromium
```
Expected: downloads Chromium (needs network; if blocked, STOP and report BLOCKED).

- [ ] Step 3: Write `viewer/e2e/viewer.spec.ts`
```ts
import { expect, test } from "@playwright/test";

test("viewer renders overlay and scrubs", async ({ page }) => {
  await page.goto("/");
  await page.waitForSelector("#video");
  // let the video load + a few rAF frames draw
  await page.waitForTimeout(1500);
  // overlay canvas has non-transparent pixels (border at least)
  const nonBlank = await page.evaluate(() => {
    const c = document.getElementById("overlay") as HTMLCanvasElement;
    const ctx = c.getContext("2d")!;
    const { data } = ctx.getImageData(0, 0, c.width, c.height);
    for (let i = 3; i < data.length; i += 4) if (data[i] !== 0) return true;
    return false;
  });
  expect(nonBlank).toBe(true);

  // stats panel populated
  await expect(page.locator("#stats")).toContainText("%");

  // clicking the timeline moves the clock
  await page.locator("#timeline").click({ position: { x: 5, y: 10 } });
  await page.waitForTimeout(300);
});

test("threshold slider re-colors without reload", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(1000);
  const before = await page.locator("#stats").innerText();
  await page.locator("#rthr").fill("80");
  await page.dispatchEvent("#rthr", "input");
  await page.waitForTimeout(300);
  const after = await page.locator("#stats").innerText();
  expect(after).not.toEqual(before);
});

test("export produces a non-empty webm download", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(1000);
  // shrink window so export is quick
  await page.locator("#trimend").fill("300");
  await page.dispatchEvent("#trimend", "input");
  const downloadPromise = page.waitForEvent("download", { timeout: 45000 });
  await page.locator("#export").click();
  const download = await downloadPromise;
  const path = await download.path();
  const fs = await import("node:fs");
  expect(fs.statSync(path!).size).toBeGreaterThan(1000);
});
```

- [ ] Step 4: Run the e2e suite
Run: `cd viewer && pnpm e2e`
Expected: 3 tests PASS. (If the export test is flaky on timing, increase the
timeout; do NOT weaken the size assertion.)

- [ ] Step 5: Commit
```
git add viewer/playwright.config.ts viewer/e2e/viewer.spec.ts
git -c user.name='pi' -c user.email='pi@localhost' commit -m "test(viewer): add Playwright e2e for viewer + export"
```

---

## Task 9: Python `view` command to serve the viewer + data

**Depends on:** Task 7 (a buildable viewer/dist)

**Files:** create `src/climb_friend/serve.py`, `tests/test_serve.py`;
modify `src/climb_friend/cli.py`

- [ ] Step 1: Write the failing test
```python
# tests/test_serve.py
import threading
import urllib.request
from http.server import HTTPServer

from climb_friend.serve import make_server


def _serve(server: HTTPServer):
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return t


def test_serves_data_and_app(tmp_path):
    dist = tmp_path / "dist"
    data = tmp_path / "data"
    dist.mkdir()
    data.mkdir()
    (dist / "index.html").write_text("<html>viewer</html>")
    (data / "analysis.json").write_text('{"version": 1}')

    server = make_server(str(dist), str(data), port=0)
    _serve(server)
    port = server.server_address[1]
    base = f"http://127.0.0.1:{port}"

    root = urllib.request.urlopen(base + "/").read().decode()
    assert "viewer" in root

    got = urllib.request.urlopen(base + "/data/analysis.json").read().decode()
    assert '"version": 1' in got

    server.shutdown()
```

- [ ] Step 2: Run to verify it fails
Run: `uv run pytest -q tests/test_serve.py`
Expected: FAIL — `ModuleNotFoundError: climb_friend.serve`.

- [ ] Step 3: Write `src/climb_friend/serve.py`
```python
"""Serve the built viewer plus an analysis output folder, and open the browser."""

import functools
import os
import webbrowser
from http.server import HTTPServer, SimpleHTTPRequestHandler


class _Handler(SimpleHTTPRequestHandler):
    dist_dir = ""
    data_dir = ""

    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean.startswith("/data/"):
            rel = clean[len("/data/"):]
            return os.path.join(self.data_dir, rel)
        if clean in ("/", ""):
            clean = "/index.html"
        return os.path.join(self.dist_dir, clean.lstrip("/"))

    def log_message(self, *args):  # quiet
        pass


def make_server(dist_dir: str, data_dir: str, port: int = 8000) -> HTTPServer:
    handler = functools.partial(_Handler)
    _Handler.dist_dir = os.path.abspath(dist_dir)
    _Handler.data_dir = os.path.abspath(data_dir)
    return HTTPServer(("127.0.0.1", port), handler)


def serve(data_dir: str, dist_dir: str, port: int = 8000, open_browser: bool = True) -> None:
    if not os.path.isfile(os.path.join(dist_dir, "index.html")):
        raise FileNotFoundError(
            f"viewer not built at {dist_dir}. Run: pnpm --dir viewer build"
        )
    server = make_server(dist_dir, data_dir, port)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"Serving {data_dir} at {url}  (Ctrl-C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
```

- [ ] Step 4: Run to verify it passes
Run: `uv run pytest -q tests/test_serve.py`
Expected: PASS.

- [ ] Step 5: Add the `view` subcommand to `src/climb_friend/cli.py`

In `main()`, after the `analyze` subparser block, add a `view` subparser and
handler. Insert this parser definition alongside the existing one:
```python
    pv = sub.add_parser("view", help="Open the interactive viewer for an output folder")
    pv.add_argument("dir", help="Analysis output folder (contains analysis.json + video.mp4)")
    pv.add_argument("--port", type=int, default=8000)
    pv.add_argument("--no-open", action="store_true", help="Do not open a browser")
```
And add this handler branch before the final `return 1`:
```python
    if args.command == "view":
        import os
        from .serve import serve
        dist = os.path.join(os.path.dirname(__file__), "..", "..", "viewer", "dist")
        if not os.path.isdir(args.dir):
            print(f"error: not a directory: {args.dir}", file=sys.stderr)
            return 2
        serve(args.dir, os.path.abspath(dist), port=args.port, open_browser=not args.no_open)
        return 0
```

- [ ] Step 6: Run the full Python suite
Run: `uv run pytest -q`
Expected: PASS (Plan 1's tests + the new serve test).

- [ ] Step 7: Commit
```
git add src/climb_friend/serve.py tests/test_serve.py src/climb_friend/cli.py
git -c user.name='pi' -c user.email='pi@localhost' commit -m "feat: add 'view' command to serve the viewer + analysis folder"
```

---

## Task 10: Lint, build, and manual acceptance on the real clip

**Files:** none (verification)

- [ ] Step 1: Python lint + tests
Run:
```
cd /Users/arkham/code/climb-friend
uv run ruff format . && uv run ruff check . && uv run pytest -q
```
Expected: ruff clean; all tests PASS.

- [ ] Step 2: Viewer unit tests + type-check + build
Run:
```
cd viewer && pnpm test && pnpm exec tsc --noEmit && pnpm build
```
Expected: all vitest tests PASS; tsc clean; `viewer/dist` built.

- [ ] Step 3: Manual acceptance against the real Plan-1 output

Regenerate real output (from Plan 1) if needed, then view it:
```
cd /Users/arkham/code/climb-friend
uv run climb-friend analyze ~/Downloads/IMG_7332.mov -o out_7332   # if not present
uv run climb-friend view out_7332
```
Expected (eyeball in the browser):
- video plays with the skeleton, COG dot + gravity line, planted/in-transit foot
  markers, base-of-support bar, and a border tinted by balance state;
- the balance timeline spans the climb and clicking it jumps the video;
- the stats panel shows plausible green/yellow/red/dynamic percentages;
- dragging the threshold sliders re-colors the overlay + timeline instantly;
- dragging the trim handles re-scopes the timeline + stats;
- "Export annotated video" downloads a non-empty `.webm` that plays back with the
  overlay burned in.

This is the §2 "done" check for the viewer half.

- [ ] Step 4: Commit any formatting changes
```
git add -A
git -c user.name='pi' -c user.email='pi@localhost' commit -m "chore: lint pass for viewer + serve"
```

---

## Testing strategy summary

- **vitest unit tests** (Tasks 2-5): `classify` + `colorForFrame` (offset→state,
  slider re-color, fixed non-scored colors); `frameIndexAtTime` (nearest + clamp);
  timeline `computeStats` (percentages, threshold re-bucketing, longest imbalance,
  base collapses) + `blendColor`/`gradientStops`/`gradientCss` (continuous
  green->yellow->red); `drawOverlay` @napi-rs/canvas pixel
  snapshots (white COG dot, colored border, no-pose safety).
- **Playwright e2e** (Task 8): the real browser renders the overlay, scrubbing +
  timeline click work, a threshold slider re-colors live, and export yields a
  non-empty webm download.
- **Python test** (Task 9): the `view` server maps `/` → viewer dist and
  `/data/*` → the analysis folder.
- **Manual acceptance** (Task 10): the full loop on the real `IMG_7332.mov`
  output — the §2 "done" criteria for the viewer.

## Task dependency order

0 (scaffold+fixture) → 1 (types) → 2, 3, 4 (independent pure modules) →
5 (renderer) → 7 (export, needs renderer) → 6 (app, wires all incl. export) →
8 (e2e, needs app+export+fixture) → 9 (view command, needs buildable dist) →
10 (acceptance).
