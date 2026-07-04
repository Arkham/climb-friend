import { describe, expect, test } from "vitest";
import { blendColor, classify, colorForFrame, overlayColor, STATE_COLORS } from "../src/colors";
import type { Frame } from "../src/types";

function frame(state: Frame["balance"]["state"], offset: number | null): Frame {
  return {
    i: 0,
    t: 0,
    confidence: 1,
    active: true,
    landmarks: [],
    cog: null,
    contacts: null,
    base_of_support: null,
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
    const c = blendColor(0.1, T);
    const [r, g, b] = c.match(/\d+/g)!.map(Number);
    expect(r).toBeGreaterThan(62);
    expect(r).toBeLessThan(224);
    expect(g).toBeLessThan(196);
    expect(g).toBeGreaterThan(169);
    expect(b).toBeLessThan(109);
    expect(b).toBeGreaterThan(46);
  });
  test("overlayColor blends scored frames, keeps fixed colors otherwise", () => {
    expect(overlayColor(frame("red", 0.4), T)).toBe("rgb(226, 86, 74)");
    expect(overlayColor(frame("dynamic", null), T)).toBe(STATE_COLORS.dynamic);
  });
});
