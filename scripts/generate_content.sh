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
  --topic "${IG2_TOPIC:-animated educational stories for Indian learners}" \
  --output-dir output/second_niche
python -m src.video_factory \
  --topic "${IG_PRODUCT_TOPIC:-practical digital products for content creators}" \
  --output-dir output/product_store
python -m src.product_factory \
  --plan output/product_store/plan.json \
  --output-dir output/product_store/download
