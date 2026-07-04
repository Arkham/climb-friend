#!/usr/bin/env bash
# Download the MediaPipe pose_landmarker_heavy model used by `climb-friend analyze`.
# The ~30MB model is not checked into git; run this once after cloning.
set -euo pipefail

URL="https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task"
DEST_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/models"
DEST="$DEST_DIR/pose_landmarker_heavy.task"

mkdir -p "$DEST_DIR"
if [ -f "$DEST" ]; then
  echo "model already present: $DEST"
  exit 0
fi

echo "Downloading pose_landmarker_heavy.task (~30MB)…"
if command -v curl >/dev/null 2>&1; then
  curl -fSL "$URL" -o "$DEST"
elif command -v wget >/dev/null 2>&1; then
  wget -O "$DEST" "$URL"
else
  echo "error: need curl or wget to download the model" >&2
  exit 1
fi
echo "wrote $DEST"
