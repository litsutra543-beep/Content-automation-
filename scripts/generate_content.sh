#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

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

python -m src.video_factory --channel youtube --topic "$youtube_topic" --output-dir output/youtube
python -m src.video_factory --channel instagram --topic "$instagram_topic" --output-dir output/instagram
python -m src.video_factory --channel facebook --topic "$facebook_topic" --output-dir output/facebook
