import { describe, expect, test } from "vitest";
import { computeStats, gradientCss, gradientStops } from "../src/timeline";
import type { Analysis, BaseKind, Frame } from "../src/types";

function f(
  i: number,
  state: Frame["balance"]["state"],
  offset: number | null,
  active: boolean,
  kind: BaseKind = "two_feet",
): Frame {
  return {
    i,
    t: i / 10,
    confidence: 1,
    active,
    landmarks: [],
    cog: null,
    contacts: null,
    base_of_support:
      state === "dynamic" ? { x_min: 0, x_max: 0, kind: "none" } : { x_min: 0.4, x_max: 0.6, kind },
    balance: { state, offset },
  };
}

function analysis(frames: Frame[]): Analysis {
  return {
    version: 1,
    video: {
      path: "v",
      width: 100,
      height: 100,
      fps: 10,
      frame_count: frames.length,
      duration_s: frames.length / 10,
    },
    params: {},
    floor: { y: 0.9, auto: true },
    climb_window: { start_t: 0, end_t: frames.length / 10, auto: true },
    landmark_names: [],
    frames,
  };
}

const T = { yellow: 0.15, red: 0.35 };

describe("computeStats", () => {
  test("percentages over active frames", () => {
    const a = analysis([
      f(0, "idle", null, false),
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
    expect(computeStats(a, { yellow: 0.15, red: 0.35 }, { start_t: 0, end_t: 0.1 }).pct.red).toBe(
      100,
    );
    expect(computeStats(a, { yellow: 0.15, red: 0.5 }, { start_t: 0, end_t: 0.1 }).pct.yellow).toBe(
      100,
    );
  });

  test("longest imbalance run in seconds", () => {
    const a = analysis([
      f(0, "green", 0.05, true),
      f(1, "red", 0.5, true),
      f(2, "yellow", 0.2, true),
      f(3, "green", 0.05, true),
    ]);
    expect(computeStats(a, T, { start_t: 0, end_t: 0.3 }).longestImbalanceS).toBeCloseTo(0.2);
  });
});

describe("gradientStops / gradientCss", () => {
  test("one blended color stop per frame in the window", () => {
    const a = analysis([
      f(0, "green", 0.05, true),
      f(1, "green", 0.05, true),
      f(2, "red", 0.5, true),
    ]);
    const stops = gradientStops(a, T, { start_t: 0, end_t: 0.2 });
    expect(stops.length).toBe(3);
    expect(stops[0].css).toMatch(/^rgb\(/);
    expect(stops[2].css).toMatch(/^rgb\(/);
  });

  test("builds a left-to-right linear-gradient string", () => {
    const css = gradientCss([
      { frac: 0, css: "rgb(1, 2, 3)" },
      { frac: 1, css: "rgb(4, 5, 6)" },
    ]);
    expect(css).toContain("linear-gradient(to right,");
    expect(css).toContain("rgb(1, 2, 3) 0.00%");
    expect(css).toContain("rgb(4, 5, 6) 100.00%");
  });
});
