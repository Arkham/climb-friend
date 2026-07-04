import { STATE_COLORS, colorForFrame, overlayColor } from "./colors";
import type { Analysis, Frame, Thresholds } from "./types";

export interface Window {
  start_t: number;
  end_t: number;
}
export interface GradientStop {
  frac: number;
  css: string;
}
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
