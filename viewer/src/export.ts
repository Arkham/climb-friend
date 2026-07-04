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
    const done = () => {
      video.removeEventListener("seeked", done);
      res();
    };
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
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d")!;

  if (typeof MediaRecorder === "undefined" || typeof canvas.captureStream !== "function") {
    throw new Error("video export is not supported in this browser");
  }

  const stream = canvas.captureStream(analysis.video.fps);
  const mime = MediaRecorder.isTypeSupported("video/webm;codecs=vp9")
    ? "video/webm;codecs=vp9"
    : "video/webm";
  const rec = new MediaRecorder(stream, { mimeType: mime });
  const chunks: BlobPart[] = [];
  rec.ondataavailable = (e) => {
    if (e.data.size) chunks.push(e.data);
  };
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
      if (f)
        drawOverlay(
          ctx,
          f,
          { width: W, height: H },
          { thresholds: opts.thresholds, show: opts.show, names: analysis.landmark_names },
        );
      const span = opts.win.end_t - opts.win.start_t || 1;
      opts.onProgress?.(Math.min(1, (video.currentTime - opts.win.start_t) / span));
    };
    const step = () => {
      drawCurrent();
      if (video.currentTime >= opts.win.end_t || video.ended) {
        resolve();
        return;
      }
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
