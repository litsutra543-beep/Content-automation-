#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS_DIR="$ROOT/tools"
PROJECT="$TOOLS_DIR/ricksclips-action-project"
CHECKER="$TOOLS_DIR/ricks-clips-checker"
PYTHON="$TOOLS_DIR/.venv/bin/python"
PLAN=""
OUTPUT=""

usage() {
  echo "Usage: bash scripts/render_ricks_clip.sh --plan FILE --output FILE" >&2
}

while (($#)); do
  case "$1" in
    --plan) PLAN="${2:?--plan requires a file}"; shift 2 ;;
    --output) OUTPUT="${2:?--output requires a file}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage; exit 2 ;;
  esac
done

[[ -s "$PLAN" ]] || { printf 'Plan file is missing: %s\n' "$PLAN" >&2; exit 1; }
[[ -x "$PYTHON" ]] || { echo "Python environment is missing; run scripts/setup_tools.sh." >&2; exit 1; }
[[ -d "$PROJECT/web" ]] || { echo "Ricks project is missing; run scripts/setup_tools.sh." >&2; exit 1; }

mkdir -p "$(dirname "$OUTPUT")"
SCRIPT_FILE="$PROJECT/script.txt"
VOICE_FILE="$PROJECT/voice.mp3"
FRAMES_DIR="$PROJECT/frames"
QA_DIR="$(dirname "$OUTPUT")/ricks-qa"

"$PYTHON" - "$PLAN" "$SCRIPT_FILE" <<'PY'
import json
import sys
from pathlib import Path

plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
script = plan.get("script")
if not isinstance(script, str) or not script.strip():
    raise SystemExit("The SEO plan has no narration script.")
Path(sys.argv[2]).write_text(script.strip() + "\n", encoding="utf-8")
PY

"$TOOLS_DIR/.venv/bin/edge-tts" \
  --voice "${RICKS_VOICE:-en-US-GuyNeural}" \
  --text-file "$SCRIPT_FILE" \
  --write-media "$VOICE_FILE"

duration="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$VOICE_FILE")"
frame_range="$(node - "$PROJECT/web/story.js" "$duration" <<'NODE'
const fs = require("node:fs");
const path = process.argv[2];
const seconds = Number(process.argv[3]);
if (!Number.isFinite(seconds) || seconds <= 0) throw new Error("Narration duration is invalid.");
const source = fs.readFileSync(path, "utf8");
const match = source.match(/export const FPS = (\d+), TOTAL = (\d+)/);
if (!match) throw new Error("The Ricks story must export FPS and TOTAL.");
const fps = Number(match[1]);
const total = Math.max(1, Math.ceil(seconds * fps));
fs.writeFileSync(path, source.replace(match[0], `export const FPS = ${fps}, TOTAL = ${total}`));
console.log(`${fps} ${total}`);
NODE
)"
read -r fps total <<<"$frame_range"

mkdir -p "$FRAMES_DIR"
(
  cd "$PROJECT"
  node render.mjs frames "0-$((total - 1))" 1 0.94
)

ffmpeg -hide_banner -loglevel error -y \
  -framerate "$fps" -i "$FRAMES_DIR/f%04d.jpg" \
  -i "$VOICE_FILE" \
  -map 0:v:0 -map 1:a:0 -c:v libx264 -preset veryfast -crf 18 \
  -pix_fmt yuv420p -af "loudnorm=I=-14:TP=-1.5:LRA=7" \
  -c:a aac -b:a 192k -shortest -movflags +faststart "$OUTPUT"

video_info="$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 "$OUTPUT")"
audio_info="$(ffprobe -v error -select_streams a:0 -show_entries stream=codec_type -of csv=p=0 "$OUTPUT")"
[[ "$video_info" == "1080,1920" && "$audio_info" == "audio" ]] || {
  printf 'Output validation failed (video=%s, audio=%s).\n' "$video_info" "$audio_info" >&2
  exit 1
}

mkdir -p "$QA_DIR"
"$PYTHON" "$CHECKER/scripts/measure.py" "$OUTPUT" --out "$QA_DIR"
"$PYTHON" "$CHECKER/scripts/compare.py" "$QA_DIR"
printf 'Ricks Clips video: %s\nStyle report: %s/report.md\n' "$OUTPUT" "$QA_DIR"
