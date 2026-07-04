import { describe, expect, test } from "vitest";
import { frameAtTime, frameIndexAtTime } from "../src/analysis";
import type { Analysis } from "../src/types";

function mk(nFrames: number, fps: number): Analysis {
  return {
    version: 1,
    video: {
      path: "v.mp4",
      width: 100,
      height: 200,
      fps,
      frame_count: nFrames,
      duration_s: nFrames / fps,
    },
    params: {},
    floor: { y: 0.9, auto: true },
    climb_window: { start_t: 0, end_t: nFrames / fps, auto: true },
    landmark_names: [],
    frames: Array.from({ length: nFrames }, (_, i) => ({
      i,
      t: i / fps,
      confidence: 1,
      active: true,
      landmarks: [],
      cog: null,
      contacts: null,
      base_of_support: null,
      balance: { state: "idle" as const, offset: null },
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
