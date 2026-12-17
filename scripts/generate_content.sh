#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

main_args=()
selected_topic="${TOPIC:-}"
if [[ -z "$selected_topic" && -f .memory/next_topics.json ]]; then
  selected_topic="$(python scripts/select_next_topic.py)"
fi
if [[ -n "$selected_topic" ]]; then
  main_args=(--topic "$selected_topic")
fi

python -m src.video_factory "${main_args[@]}" --output-dir output/main
python -m src.video_factory \
  --topic "${YT2_TOPIC:-A famous true story of a clever historical scam}" \
  --output-dir output/youtube_second
python -m src.video_factory \
  --topic "${IG_TOPIC_1:-A Roblox student exam POV story}" \
  --output-dir output/instagram_first
python -m src.video_factory \
  --topic "${IG_TOPIC_2:-A broke versus rich Roblox friendship story}" \
  --output-dir output/instagram_second
python -m src.video_factory \
  --topic "${FB_TOPIC_1:-A 48 Laws of Power lesson told with stickman diagrams}" \
  --output-dir output/facebook_first
python -m src.video_factory \
  --topic "${FB_TOPIC_2:-A dark psychology rich people trick explained with stickman motion}" \
  --output-dir output/facebook_second
