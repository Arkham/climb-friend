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
