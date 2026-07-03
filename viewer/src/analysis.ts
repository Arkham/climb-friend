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
