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
  const scored =
    b.offset != null && (b.state === "green" || b.state === "yellow" || b.state === "red");
  const key = scored ? classify(b.offset as number, t) : b.state;
  return { key, css: STATE_COLORS[key] ?? "#ffffff" };
}

function hexToRgb(hex: string): [number, number, number] {
  const h = hex.replace("#", "");
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}

function mix(c1: string, c2: string, t: number): string {
  const a = hexToRgb(c1);
  const b = hexToRgb(c2);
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
  const scored =
    b.offset != null && (b.state === "green" || b.state === "yellow" || b.state === "red");
  return scored ? blendColor(b.offset as number, t) : (STATE_COLORS[b.state] ?? "#ffffff");
}
