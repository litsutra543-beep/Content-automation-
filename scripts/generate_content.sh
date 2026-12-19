#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if [[ -x "$ROOT/tools/.venv/bin/python" ]]; then
  export PATH="$ROOT/tools/.venv/bin:$PATH"
fi

batch="${CONTENT_BATCH:-manual}"
if [[ "$batch" == "evening" ]]; then
  youtube_topic="${TOPIC:-${YT_EVENING_TOPIC:-The true story of an ingenious historical heist}}"
  instagram_topic="${IG_EVENING_TOPIC:-A Roblox-style exam-day friendship story}"
  facebook_topic="${FB_EVENING_TOPIC:-An ethical lesson about influence and power}"
else
  youtube_topic="${TOPIC:-${YT_MORNING_TOPIC:-The historical scam that fooled a city}}"
  instagram_topic="${IG_MORNING_TOPIC:-A Roblox-style broke-versus-rich story}"
  facebook_topic="${FB_MORNING_TOPIC:-A practical lesson about power and persuasion}"
fi

python -m src.seo_planner --topic "$youtube_topic" --output output/youtube/plan.json
bash scripts/render_ricks_clip.sh \
  --plan output/youtube/plan.json \
  --output output/youtube/content.mp4

for channel in instagram facebook; do
  mkdir -p "output/$channel"
  cp output/youtube/content.mp4 "output/$channel/content.mp4"
  cp output/youtube/plan.json "output/$channel/plan.json"
done
