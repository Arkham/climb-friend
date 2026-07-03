import { describe, expect, test } from "vitest";
import { createCanvas } from "@napi-rs/canvas";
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
    const [r, g, b] = px(ctx, 100, 100);
    expect(r).toBeGreaterThan(230);
    expect(g).toBeGreaterThan(230);
    expect(b).toBeGreaterThan(230);
  });

  test("gravity line reflects the balance color (green)", () => {
    const c = createCanvas(200, 200);
    const ctx = c.getContext("2d") as any;
    drawOverlay(ctx, greenFrame(), { width: 200, height: 200 }, OPTS);
    // gravity line runs down from the COG (100,100); sample below the white dot
    const [r, g, b] = px(ctx, 100, 145);
    expect(g).toBeGreaterThan(r);
    expect(g).toBeGreaterThan(b);
  });

  test("no border is drawn around the frame edges", () => {
    const c = createCanvas(200, 200);
    const ctx = c.getContext("2d") as any;
    drawOverlay(ctx, greenFrame(), { width: 200, height: 200 }, OPTS);
    // the extreme corners stay transparent (no full-image frame)
    expect(px(ctx, 1, 199).reduce((a, b) => a + b, 0)).toBe(0);
    expect(px(ctx, 199, 199).reduce((a, b) => a + b, 0)).toBe(0);
  });

  test("no_pose frame draws nothing at the center (no crash, no COG)", () => {
    const c = createCanvas(200, 200);
    const ctx = c.getContext("2d") as any;
    const f = greenFrame();
    f.cog = null; f.contacts = null; f.base_of_support = null; f.landmarks = [];
    f.balance = { state: "no_pose", offset: null };
    expect(() => drawOverlay(ctx, f, { width: 200, height: 200 }, OPTS)).not.toThrow();
    const [r, g, b] = px(ctx, 100, 100);
    expect(r + g + b).toBeLessThan(30);
  });
});
