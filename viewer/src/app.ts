import { frameAtTime, loadAnalysis } from "./analysis";
import { STATE_COLORS } from "./colors";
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
  const win: Window = {
    start_t: analysis.climb_window.start_t,
    end_t: analysis.climb_window.end_t,
  };
  const show = { skeleton: true, cog: true, base: true };
  const opts = (): RenderOpts => ({ thresholds, show, names: analysis.landmark_names });

  // Keep the drawing buffer matched to the video's displayed size so overlay
  // coordinates (normalized * canvas size) line up with the frame.
  function syncSize() {
    if (canvas.width !== video.clientWidth || canvas.height !== video.clientHeight) {
      canvas.width = video.clientWidth;
      canvas.height = video.clientHeight;
    }
  }
  function paint() {
    syncSize();
    const f = frameAtTime(analysis, video.currentTime);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (f) drawOverlay(ctx, f, { width: canvas.width, height: canvas.height }, opts());
    ($("scrub") as HTMLInputElement).value = String((video.currentTime / dur) * 1000);
    $("clock").textContent = `${video.currentTime.toFixed(1)}s`;
  }
  // Drive continuous redraw only while playing; otherwise repaint on demand
  // (seek, resize, control changes) so an idle/paused viewer costs no CPU.
  function loop() {
    paint();
    if (!video.paused && !video.ended) requestAnimationFrame(loop);
  }
  video.addEventListener("play", () => requestAnimationFrame(loop));
  video.addEventListener("seeked", paint);
  video.addEventListener("loadeddata", paint);
  new ResizeObserver(paint).observe(video);
  paint();

  $("playpause").onclick = () => {
    if (video.paused) video.play();
    else video.pause();
  };
  video.onplay = () => ($("playpause").textContent = "⏸");
  video.onpause = () => ($("playpause").textContent = "▶");

  ($("scrub") as HTMLInputElement).oninput = (e) => {
    video.currentTime = (Number((e.target as HTMLInputElement).value) / 1000) * dur;
    paint();
  };

  // timeline strip: a smooth green->yellow->red gradient from the per-frame offset
  function drawTimeline() {
    $("timeline").style.background = gradientCss(gradientStops(analysis, thresholds, win));
  }
  $("timeline").onclick = (e) => {
    const r = ($("timeline") as HTMLElement).getBoundingClientRect();
    video.currentTime = win.start_t + ((e.clientX - r.left) / r.width) * (win.end_t - win.start_t);
  };

  function drawStats() {
    const s = computeStats(analysis, thresholds, win);
    const g = s.pct.green ?? 0;
    const y = s.pct.yellow ?? 0;
    const r = s.pct.red ?? 0;
    const d = s.pct.dynamic ?? 0;
    const seg = (w: number, c: string) => `<span style="width:${w}%;background:${c}"></span>`;
    const dot = (c: string) => `<i class="dot" style="background:${c}"></i>`;
    const row = (c: string, label: string, val: string) =>
      `<div class="stat"><span class="stat-label">${dot(c)}${label}</span>` +
      `<span class="stat-val">${val}</span></div>`;
    $("stats").innerHTML =
      `<div class="dist">${seg(g, STATE_COLORS.green)}${seg(y, STATE_COLORS.yellow)}` +
      `${seg(r, STATE_COLORS.red)}${seg(d, STATE_COLORS.dynamic)}</div>` +
      row(STATE_COLORS.green, "Balanced", `${g.toFixed(0)}%`) +
      row(STATE_COLORS.yellow, "Slightly off", `${y.toFixed(0)}%`) +
      row(STATE_COLORS.red, "Imbalanced", `${r.toFixed(0)}%`) +
      row(STATE_COLORS.dynamic, "Dynamic", `${d.toFixed(0)}%`);
    const frow = (label: string, val: string) =>
      `<div class="stat"><span class="stat-label muted">${label}</span>` +
      `<span class="stat-val">${val}</span></div>`;
    $("flags").innerHTML =
      frow("Base collapsed while reaching", `${s.baseCollapses}×`) +
      frow("Longest imbalance", `${s.longestImbalanceS.toFixed(1)}s`) +
      frow("Low-confidence frames", `${s.lowConfidencePct.toFixed(0)}%`);
  }

  const trimStart = $("trimstart") as HTMLInputElement;
  const trimEnd = $("trimend") as HTMLInputElement;
  trimStart.value = String((win.start_t / dur) * 1000);
  trimEnd.value = String((win.end_t / dur) * 1000);
  function refreshAll() {
    $("startlbl").textContent = `${win.start_t.toFixed(1)}s`;
    $("endlbl").textContent = `${win.end_t.toFixed(1)}s`;
    $("ylbl").textContent = thresholds.yellow.toFixed(2);
    $("rlbl").textContent = thresholds.red.toFixed(2);
    const lo = (win.start_t / dur) * 100;
    const hi = (win.end_t / dur) * 100;
    ($("trimfill") as HTMLElement).style.left = `${lo}%`;
    ($("trimfill") as HTMLElement).style.width = `${Math.max(0, hi - lo)}%`;
    drawTimeline();
    drawStats();
  }
  trimStart.oninput = () => {
    win.start_t = Math.min((Number(trimStart.value) / 1000) * dur, win.end_t);
    trimStart.value = String((win.start_t / dur) * 1000);
    refreshAll();
  };
  trimEnd.oninput = () => {
    win.end_t = Math.max((Number(trimEnd.value) / 1000) * dur, win.start_t);
    trimEnd.value = String((win.end_t / dur) * 1000);
    refreshAll();
  };
  ($("ythr") as HTMLInputElement).oninput = (e) => {
    thresholds.yellow = Number((e.target as HTMLInputElement).value) / 100;
    refreshAll();
    paint();
  };
  ($("rthr") as HTMLInputElement).oninput = (e) => {
    thresholds.red = Number((e.target as HTMLInputElement).value) / 100;
    refreshAll();
    paint();
  };

  ($("tskel") as HTMLInputElement).onchange = (e) => {
    show.skeleton = (e.target as HTMLInputElement).checked;
    paint();
  };
  ($("tcog") as HTMLInputElement).onchange = (e) => {
    show.cog = (e.target as HTMLInputElement).checked;
    paint();
  };
  ($("tbase") as HTMLInputElement).onchange = (e) => {
    show.base = (e.target as HTMLInputElement).checked;
    paint();
  };

  $("export").onclick = async () => {
    const btn = $("export") as HTMLButtonElement;
    btn.disabled = true;
    $("exportstatus").textContent = "Exporting… (plays through in real time)";
    try {
      const blob = await exportOverlayVideo(video, analysis, {
        thresholds,
        show,
        win,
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
