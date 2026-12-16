#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MEMORY_REPO="${MEMORY_REPO:-mrexplain54-sys/Build-your-own-x}"
MEMORY_DIR="${MEMORY_DIR:-$ROOT/.memory}"
ACTION="${1:-pull}"

if [[ -z "${GH_PAT_1:-}" ]]; then
  printf 'GH_PAT_1 is required for private memory synchronization.\n' >&2
  exit 1
fi

case "$ACTION" in
  pull|push) ;;
  *)
    printf 'Usage: %s [pull|push]\n' "$0" >&2
    exit 2
    ;;
esac

auth="$(printf 'x-access-token:%s' "$GH_PAT_1" | base64 | tr -d '\n')"
export GIT_CONFIG_COUNT=1
export GIT_CONFIG_KEY_0=http.https://github.com/.extraheader
export GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $auth"
unset auth

if [[ "$ACTION" == pull ]]; then
  if [[ ! -d "$MEMORY_DIR/.git" ]]; then
    git clone --depth 1 "https://github.com/${MEMORY_REPO}.git" "$MEMORY_DIR"
  else
    git -C "$MEMORY_DIR" pull --ff-only
  fi
  printf 'Private memory repository loaded.\n'
  exit 0
fi

if [[ ! -d "$MEMORY_DIR/.git" ]]; then
  printf 'Memory checkout not found; run "%s pull" first.\n' "$0" >&2
  exit 1
fi
for file in skill.md vedikapersona.md vedikamemory.md reach_metrics.json next_topics.json; do
  if [[ -f "$MEMORY_DIR/$file" ]]; then
    git -C "$MEMORY_DIR" add -- "$file"
  fi
done
if git -C "$MEMORY_DIR" diff --cached --quiet; then
  printf 'No memory updates to push.\n'
  exit 0
fi
git -C "$MEMORY_DIR" -c user.name="Autopilot Memory Sync" \
  -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
  commit -m "Update autopilot memory"
git -C "$MEMORY_DIR" push
printf 'Private memory updates pushed.\n'
